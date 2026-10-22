"""Poses sintéticas para probar el motor de visión sin video ni modelo (HT-03).

Se arma un esqueleto de 33 puntos con el ángulo articular que se pide y se le
entrega a ``EjercicioSession`` en lugar de la detección de MediaPipe: así una
serie de ángulos conocida debe producir un conteo conocido, y el motor se prueba
tal cual (``app/functions.py`` no se toca). Se trabaja en píxeles de un cuadro de
640x480, como en producción, y se normaliza al final.

Geometría de cada ejercicio (vista lateral, como los videos del repositorio):
  squat / sit_to_stand: tronco vertical (o inclinado ``tronco`` grados), el muslo
      forma ``angulo`` con el tronco en la cadera.
  pushup: cuerpo horizontal (cadera hundida ``cadera`` px), el antebrazo forma
      ``angulo`` con el brazo en el codo.
  knee_extension: sentado con el muslo horizontal; una pierna forma ``angulo`` en
      la rodilla y la otra queda flexionada a 90°.
``asimetria`` separa los dos lados: uno queda en ``angulo + asimetria/2`` y el otro
en ``angulo - asimetria/2``.
"""

from math import cos, radians, sin

import numpy as np
from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

from app import functions as F

ANCHO, ALTO = 640, 480
FPS = 30
SEGMENTO = 120  # largo de cada hueso en px: con esto el redondeo a píxel entero mueve el ángulo < 0,5°

# (reposo, punto de llegada) de un ciclo completo por ejercicio, con margen sobre los umbrales del motor.
CICLO = {
    "squat": (170.0, 90.0),
    "pushup": (170.0, 70.0),
    "sit_to_stand": (80.0, 175.0),
    "knee_extension": (90.0, 175.0),
}
EJERCICIOS = tuple(CICLO)

# Índices BlazePose de cada lado: (hombro, codo, muñeca, cadera, rodilla, tobillo)
_LADO_A = (12, 14, 16, 24, 26, 28)
_LADO_B = (11, 13, 15, 23, 25, 27)


def _u(grados):
    """Vector unitario a ``grados`` de la vertical hacia arriba, girando hacia adelante (+x)."""
    r = radians(grados)
    return sin(r), -cos(r)


def _mas(p, v, largo=SEGMENTO):
    return p[0] + largo * v[0], p[1] + largo * v[1]


def _lado_squat(angulo, tronco):
    cadera = (320.0, 200.0)
    hombro = _mas(cadera, _u(tronco))
    rodilla = _mas(cadera, _u(tronco + angulo))
    tobillo = _mas(rodilla, (0.0, 1.0))
    return {"hombro": hombro, "cadera": cadera, "rodilla": rodilla, "tobillo": tobillo,
            "codo": hombro, "muneca": hombro}


def _lado_pushup(angulo, cadera_hundida):
    hombro = (200.0, 150.0)
    codo = _mas(hombro, (0.0, 1.0))
    muneca = _mas(codo, _u(angulo))
    return {"hombro": hombro, "codo": codo, "muneca": muneca, "cadera": (350.0, 150.0 + cadera_hundida),
            "rodilla": (425.0, 150.0), "tobillo": (500.0, 150.0)}


def _lado_knee(angulo):
    cadera = (250.0, 250.0)
    rodilla = _mas(cadera, (1.0, 0.0))
    r = radians(angulo)
    tobillo = _mas(rodilla, (-cos(r), sin(r)))
    return {"hombro": (250.0, 130.0), "codo": (250.0, 190.0), "muneca": (250.0, 240.0),
            "cadera": cadera, "rodilla": rodilla, "tobillo": tobillo}


def pose(tipo, angulo, asimetria=0.0, visibilidad=1.0, tronco=0.0, cadera_hundida=0.0):
    """33 landmarks normalizados con el ángulo principal de ``tipo`` igual a ``angulo``."""
    if tipo in ("squat", "sit_to_stand"):
        lados = (_lado_squat(angulo + asimetria / 2, tronco), _lado_squat(angulo - asimetria / 2, tronco))
    elif tipo == "pushup":
        lados = (_lado_pushup(angulo + asimetria / 2, cadera_hundida),
                 _lado_pushup(angulo - asimetria / 2, cadera_hundida))
    elif tipo == "knee_extension":
        lados = (_lado_knee(angulo), _lado_knee(90.0))
    else:
        raise ValueError(tipo)

    centro = lados[0]["cadera"]
    puntos = [centro] * 33
    for indices, lado in zip((_LADO_A, _LADO_B), lados):
        for i, parte in zip(indices, ("hombro", "codo", "muneca", "cadera", "rodilla", "tobillo")):
            puntos[i] = lado[parte]
    return [NormalizedLandmark(x=x / ANCHO, y=y / ALTO, z=0.0, visibility=visibilidad, presence=1.0)
            for x, y in puntos]


# --------------------------------------------------------------- secuencias
def tramo(desde, hasta, segundos):
    """Ángulos de un movimiento a velocidad constante (sin repetir ``desde``)."""
    n = max(1, round(segundos * FPS))
    return [desde + (hasta - desde) * (i + 1) / n for i in range(n)]


def quieto(angulo, segundos):
    return [angulo] * max(1, round(segundos * FPS))


def ciclo(tipo, segundos=2.0, llegada=None, reposo=None):
    """Una repetición completa: reposo -> llegada -> reposo en ``segundos``."""
    base, fin = CICLO[tipo]
    base = base if reposo is None else reposo
    fin = fin if llegada is None else llegada
    return tramo(base, fin, segundos / 2) + tramo(fin, base, segundos / 2)


def armado(tipo, segundos=0.6):
    """Persona quieta en la postura inicial el tiempo suficiente para armar el conteo."""
    return quieto(CICLO[tipo][0], segundos)


# --------------------------------------------------------------- reproductor
class _LandmarkerFalso:
    def close(self):
        pass


class Reproductor:
    """``EjercicioSession`` real alimentada con poses sintéticas en vez de la cámara.

    Reemplaza solo la creación del detector y la detección (con ``monkeypatch``);
    el resto del motor (procesadores, máquina de estados, filtro, calidad) es el real.
    """

    def __init__(self, monkeypatch, tipo, usar_filtro=False):
        self._cola = []
        monkeypatch.setattr(F, "_crear_landmarker", _LandmarkerFalso)
        monkeypatch.setattr(F, "_detectar_personas", lambda _lm, _frame, _ts: self._cola.pop(0))
        self.tipo = tipo
        self.sesion = F.EjercicioSession(tipo, usar_filtro=usar_filtro)
        self.infos = []
        self._cuadro = np.zeros((ALTO, ANCHO, 3), np.uint8)
        self._t_ms = 0.0

    def cuadro(self, angulo=None, **forma):
        """Procesa un cuadro; ``angulo=None`` es un cuadro sin nadie a la vista."""
        self._cola.append([] if angulo is None else [pose(self.tipo, angulo, **forma)])
        _, info = self.sesion.procesar(self._cuadro, timestamp_ms=int(self._t_ms))
        self._t_ms += 1000 / FPS
        self.infos.append(info)
        return info

    def recorrer(self, angulos, **forma):
        for angulo in angulos:
            self.cuadro(angulo, **forma)
        return self.infos[-1]

    def nadie(self, cuadros):
        for _ in range(cuadros):
            self.cuadro(None)
        return self.infos[-1]

    @property
    def cuenta(self):
        return self.sesion.estado["count"]

    def alguna(self, clave):
        return any(info.get(clave) for info in self.infos)
