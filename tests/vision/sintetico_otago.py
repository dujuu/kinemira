"""Poses sintéticas de los perfiles de Otago (app/vision_perfiles.py): un esqueleto de 33 puntos con el valor que se pide.

Complementa tests/vision/sintetico.py (que arma las de los cuatro ejercicios con procesador propio) y reutiliza su reproductor: el
motor es el real, solo se reemplaza la detección de MediaPipe.

Geometría (píxeles de un cuadro de 640x480, lado A = índices 11/23/25/27/29/31, lado B = 12/24/26/28/30/32):
  angulo_rodilla   cadera arriba, rodilla 120 px debajo y tobillo a ``valor`` grados de la rodilla→cadera (180° = pierna recta).
  angulo_tobillo   rodilla arriba, tobillo 120 px debajo y punta del pie a ``valor`` grados del tobillo→rodilla (90° = pie en neutro).
  inclinacion_pie  talón y punta a 80 px; la punta queda ``valor`` grados más abajo que el talón (positivo = talón alzado).
  abduccion_pierna cadera y tobillo a 200 px; el tobillo se aleja ``valor`` grados de la vertical hacia el lado.
"""

from math import cos, radians, sin

from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

from app import vision_perfiles as VP
from tests.vision import sintetico as S

# (valor en reposo natural, valor al llegar con margen sobre el umbral) de cada perfil.
CICLO = {
    "ankle_pump": (90.0, 130.0),
    "knee_flexion": (175.0, 80.0),
    "heel_raise": (0.0, 28.0),
    "toe_raise": (0.0, -18.0),
    "knee_bend": (175.0, 130.0),
    "hip_abduction": (2.0, 30.0),
}
PERFILES = tuple(CICLO)


def _puntos_lado(metrica, valor, x0):
    if metrica == "angulo_rodilla":
        cadera, rodilla = (x0, 150.0), (x0, 270.0)
        r = radians(valor)
        return {"cadera": cadera, "rodilla": rodilla, "tobillo": (rodilla[0] + 120 * sin(r), rodilla[1] - 120 * cos(r))}
    if metrica == "angulo_tobillo":
        rodilla, tobillo = (x0, 200.0), (x0, 320.0)
        r = radians(valor)
        return {"rodilla": rodilla, "tobillo": tobillo, "punta": (tobillo[0] + 60 * sin(r), tobillo[1] - 60 * cos(r))}
    if metrica == "inclinacion_pie":
        talon = (x0, 400.0)
        r = radians(valor)
        return {"talon": talon, "punta": (talon[0] + 80 * cos(r), talon[1] + 80 * sin(r))}
    if metrica == "abduccion_pierna":
        cadera = (x0, 200.0)
        r = radians(valor)
        return {"cadera": cadera, "tobillo": (cadera[0] + 200 * sin(r), cadera[1] + 200 * cos(r))}
    raise ValueError(metrica)


def pose_perfil(clave, valor, lado_b_visible=True):
    """33 landmarks con el valor del perfil ``clave`` igual a ``valor``.

    Con agregación «media» los dos lados valen lo mismo; con «max» o «min» solo el lado A trabaja y el B queda en reposo (así lo hace
    la persona: un lado a la vez). ``lado_b_visible=False`` deja el lado B fuera de la vista (vista de perfil)."""
    perfil = VP.PERFILES[clave]
    reposo = CICLO[clave][0]
    valor_b = valor if perfil.agregacion == "media" else reposo
    lados = (_puntos_lado(perfil.metrica, valor, 200.0), _puntos_lado(perfil.metrica, valor_b, 440.0))
    puntos = [(320.0, 240.0)] * 33
    visibilidad = [1.0] * 33
    for i, lado in enumerate(lados):
        for nombre, xy in lado.items():
            puntos[VP.LADOS[i][nombre]] = xy
        if i == 1 and not lado_b_visible:
            for indice in VP.LADOS[1].values():
                visibilidad[indice] = 0.0
    return [NormalizedLandmark(x=x / S.ANCHO, y=y / S.ALTO, z=0.0, visibility=v, presence=1.0)
            for (x, y), v in zip(puntos, visibilidad)]


def ciclo(clave, segundos=2.0, llegada=None):
    base, fin = CICLO[clave]
    fin = fin if llegada is None else llegada
    return S.tramo(base, fin, segundos / 2) + S.tramo(fin, base, segundos / 2)


def armado(clave, segundos=0.6):
    return S.quieto(CICLO[clave][0], segundos)


class ReproductorPerfil(S.Reproductor):
    """Igual que el reproductor de los cuatro ejercicios, pero con las poses de los perfiles de Otago."""

    def __init__(self, monkeypatch, clave, usar_filtro=False, lado_b_visible=True):
        super().__init__(monkeypatch, clave, usar_filtro=usar_filtro)
        self.lado_b_visible = lado_b_visible

    def cuadro(self, valor=None, **_):
        self._cola.append([] if valor is None else [pose_perfil(self.tipo, valor, self.lado_b_visible)])
        _, info = self.sesion.procesar(self._cuadro, timestamp_ms=int(self._t_ms))
        self._t_ms += 1000 / S.FPS
        self.infos.append(info)
        return info
