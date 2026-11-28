"""Poses sintéticas de los perfiles de Otago (app/vision_perfiles.py): un esqueleto de 33 puntos con el valor que se pide.

Complementa tests/vision/sintetico.py (que arma las de los cuatro ejercicios con procesador propio) y reutiliza su reproductor: el
motor es el real, solo se reemplaza la detección de MediaPipe.

Geometría (píxeles de un cuadro de 640x480, lado A = índices 11/23/25/27/29/31, lado B = 12/24/26/28/30/32):
  angulo_rodilla   cadera arriba, rodilla 120 px debajo y tobillo a ``valor`` grados de la rodilla→cadera (180° = pierna recta).
  angulo_tobillo   rodilla arriba, tobillo 120 px debajo y punta del pie a ``valor`` grados del tobillo→rodilla (90° = pie en neutro).
  inclinacion_pie  talón y punta a 80 px; la punta queda ``valor`` grados más abajo que el talón (positivo = talón alzado).
  abduccion_pierna cadera y tobillo a 200 px; el tobillo se aleja ``valor`` grados de la vertical hacia el lado.
Las métricas de cuerpo entero (``_puntos_cuerpo``) usan un tronco y una pierna de 200 px y un ancho de hombros de 200 px, con la
persona mirando hacia la derecha del cuadro cuando la vista es de perfil.
"""

from math import cos, radians, sin, sqrt

from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

from app import vision_perfiles as VP
from tests.vision import sintetico as S

# (valor en reposo natural, valor al llegar con margen sobre el umbral) de cada perfil.
CICLO = {
    "ankle_pump": (100.0, 140.0),      # umbrales ajustados el 28/11/2026 con videos: reposo ≤117°, llegada ≥128°
    "knee_flexion": (175.0, 80.0),
    "heel_raise": (0.0, 14.0),         # umbrales ajustados el 28/11/2026 con videos: reposo ≤2°, llegada ≥6°
    "toe_raise": (0.0, -18.0),
    "knee_bend": (175.0, 130.0),
    "hip_abduction": (2.0, 30.0),
    # modo «repeticion» de los agregados el 12/11/2026
    "head_turn": (0.0, 22.0),
    "neck_retraction": (8.0, -4.0),
    "back_extension": (0.0, 16.0),
    "trunk_rotation": (75.0, 40.0),
    "side_walk": (22.0, 60.0),
    "stair_step": (175.0, 105.0),
}
PERFILES = tuple(CICLO)
# Los que se pueden medir con un solo lado del cuerpo a la vista (los demás necesitan los dos hombros o los dos tobillos).
CON_UN_LADO = tuple(c for c in PERFILES if c not in ("head_turn", "trunk_rotation", "side_walk"))
# Los modos continuos no tienen «ciclo»: sus pruebas arman las secuencias a mano (tests/vision/test_perfiles_continuos.py).
CONTINUOS = ("tandem_stand", "one_leg_stand", "walk_backward", "tandem_walk", "tandem_walk_backward", "heel_walk", "toe_walk",
             "figure_eight", "walking_plan")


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


def _puntos_cuerpo(metrica, valor):
    """{índice BlazePose: (x, y)} con la métrica de cuerpo entero ``metrica`` igual a ``valor``."""
    if metrica == "giro_cabeza":
        return {11: (220.0, 150.0), 12: (420.0, 150.0), 0: (320.0 + 2.0 * valor, 100.0)}
    if metrica == "retraccion_cuello":
        oreja = 300.0 + 2.0 * valor
        return {23: (300.0, 350.0), 11: (300.0, 150.0), 7: (oreja, 100.0), 8: (oreja, 100.0), 0: (oreja + 30.0, 100.0),
                24: (300.0, 350.0), 12: (300.0, 150.0)}
    if metrica == "extension_tronco":
        r = radians(valor)
        hombro = (300.0 - 200 * sin(r), 350.0 - 200 * cos(r))
        oreja = (hombro[0], hombro[1] - 40.0)
        return {23: (300.0, 350.0), 24: (300.0, 350.0), 11: hombro, 12: hombro, 7: oreja, 8: oreja, 0: (oreja[0] + 30.0, oreja[1])}
    if metrica == "giro_tronco":
        return {23: (270.0, 350.0), 24: (370.0, 350.0), 11: (320.0 - valor, 150.0), 12: (320.0 + valor, 150.0)}
    if metrica in ("separacion_pies", "separacion_pies_abs"):
        t = max(-0.95, min(0.95, valor / 100.0))
        dx = 200.0 * t / sqrt(1 - t * t)           # así la separación es ``valor`` % del largo de la pierna más larga
        return {23: (320.0, 200.0), 24: (320.0, 200.0), 27: (320.0 + dx, 400.0), 28: (320.0, 400.0)}
    if metrica == "altura_pie":
        return {23: (300.0, 200.0), 24: (340.0, 200.0), 27: (300.0, 400.0 - 2.0 * valor), 28: (340.0, 400.0)}
    if metrica == "orientacion":
        return {11: (300.0, 150.0), 12: (300.0, 150.0), 23: (300.0, 350.0), 24: (300.0, 350.0), 7: (300.0, 100.0), 8: (300.0, 100.0),
                0: (300.0 + 2.0 * valor, 100.0)}
    raise ValueError(metrica)


def pose_perfil(clave, valor, lado_b_visible=True):
    """33 landmarks con el valor del perfil ``clave`` igual a ``valor``.

    Con agregación «media» los dos lados valen lo mismo; con «max» o «min» solo el lado A trabaja y el B queda en reposo (así lo hace
    la persona: un lado a la vez). ``lado_b_visible=False`` deja el lado B fuera de la vista (vista de perfil)."""
    perfil = VP.PERFILES[clave]
    puntos = [(320.0, 240.0)] * 33
    visibilidad = [1.0] * 33
    if perfil.de_cuerpo:
        for indice, xy in _puntos_cuerpo(perfil.metrica, valor).items():
            puntos[indice] = xy
    else:
        reposo = CICLO[clave][0]
        valor_b = valor if perfil.agregacion == "media" else reposo
        for i, lado in enumerate((_puntos_lado(perfil.metrica, valor, 200.0), _puntos_lado(perfil.metrica, valor_b, 440.0))):
            for nombre, xy in lado.items():
                puntos[VP.LADOS[i][nombre]] = xy
    if not lado_b_visible:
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
