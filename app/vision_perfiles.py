"""Perfiles de evaluación por cámara de los ejercicios del Programa de Otago.

Un *perfil* es la descripción de un ejercicio en datos: qué se mide (un ángulo o una inclinación sobre los puntos del cuerpo),
desde qué lado de la cámara, a partir de qué valor se considera que la persona está en reposo y a partir de cuál que llegó, y
cuánto debe recorrer para que la repetición cuente como completa. Un solo procesador genérico (``functions._procesar_perfil``)
cuenta las repeticiones de todos los perfiles; agregar o ajustar un ejercicio es cambiar una fila de esta tabla, sin escribir otro
procesador de ~130 líneas.

Este módulo no importa MediaPipe, OpenCV ni ``functions``: son funciones puras sobre las coordenadas, para probarlas sin cámara ni modelo.

ESTADO DE LOS UMBRALES — **SIN CALIBRAR**. Todos los valores de ``reposo``, ``llegada`` y ``rango_minimo`` son una *heurística de
partida* sacada de la geometría del movimiento descrito en el manual de Otago, **no** de mediciones sobre personas. No hay literatura
que los respalde: se ajustan con ``scripts/calibrar_ejercicio.py`` y el protocolo de ``docs/calibracion_otago.md``. Mientras
``calibrado`` sea ``False`` el resultado de la cámara es orientativo, y así debe leerse.

Desde el 12/11/2026 los 23 ejercicios de Otago tienen medición por cámara. Además de las repeticiones (``modo="repeticion"``) hay
tres modos más, porque no todo ejercicio es «ir y volver»:

* ``sostenida``    posturas que se mantienen: la cuenta son los **segundos** que la persona pasa en la postura;
* ``alternancia``  caminatas: la cuenta sube cada vez que el valor (con signo) cambia de lado, es decir, en cada **paso**
                   (o cada ``por_cuenta`` cambios: dos giros = una **vuelta**);
* ``actividad``    caminata libre: la cuenta son los **minutos** en que se siguen detectando pasos.

Los ejercicios que antes figuraban como «no medibles» (``SIN_MEDICION_POR_CAMARA``, hoy vacío) se miden con una aproximación 2D cuyas
limitaciones quedan escritas en el ``supuesto`` de cada perfil: son los que más dependen de la calibración.
"""

from dataclasses import dataclass
from math import acos, atan2, degrees, hypot

# Índices BlazePose (33 puntos) por lado. «A» y «B» son los dos lados del cuerpo; cuál es izquierda y cuál derecha da igual aquí
# porque cada perfil agrega los dos (con la misma convención que ya usa el motor: 23/25/27 y 24/26/28).
LADOS = (
    {"hombro": 11, "cadera": 23, "rodilla": 25, "tobillo": 27, "talon": 29, "punta": 31},
    {"hombro": 12, "cadera": 24, "rodilla": 26, "tobillo": 28, "talon": 30, "punta": 32},
)
VISIBILIDAD_MINIMA = 0.5      # igual criterio que el motor (functions.VISIBILIDAD_MINIMA)


# --------------------------------------------------------------------------------------------------------- geometría
def angulo_en(a, b, c):
    """Ángulo (grados) en el punto ``b`` entre los segmentos b→a y b→c. Los puntos son (x, y) en píxeles."""
    v1 = (a[0] - b[0], a[1] - b[1])
    v2 = (c[0] - b[0], c[1] - b[1])
    n1, n2 = hypot(*v1), hypot(*v2)
    if n1 == 0 or n2 == 0:
        return None
    coseno = (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)
    return degrees(acos(max(-1.0, min(1.0, coseno))))


def angulo_rodilla(p):
    """Cadera-rodilla-tobillo: ~180° con la pierna recta, baja al flexionarla."""
    return angulo_en(p["cadera"], p["rodilla"], p["tobillo"])


def angulo_tobillo(p):
    """Rodilla-tobillo-punta del pie: ~90° con el pie en neutro, sube al apuntarlo hacia abajo y baja al tirarlo hacia uno."""
    return angulo_en(p["rodilla"], p["tobillo"], p["punta"])


def inclinacion_pie(p):
    """Inclinación del pie (talón→punta) respecto del suelo, en grados con signo: **positiva con el talón arriba** (se alza sobre
    las puntas), ~0 con el pie plano, **negativa con la punta arriba** (se apoya en los talones). Vista de perfil."""
    dx = abs(p["punta"][0] - p["talon"][0])
    dy = p["punta"][1] - p["talon"][1]          # y crece hacia abajo: talón más alto que la punta => dy > 0
    return degrees(atan2(dy, dx if dx > 1e-6 else 1e-6))


def abduccion_pierna(p):
    """Separación de la pierna respecto de la vertical que baja desde la cadera (cadera→tobillo), en grados. ~0 de pie con la
    pierna recta, sube al levantarla hacia un lado. Vista de frente."""
    dx = abs(p["tobillo"][0] - p["cadera"][0])
    dy = p["tobillo"][1] - p["cadera"][1]
    return degrees(atan2(dx, dy if dy > 1e-6 else 1e-6))


METRICAS = {
    "angulo_rodilla": angulo_rodilla,
    "angulo_tobillo": angulo_tobillo,
    "inclinacion_pie": inclinacion_pie,
    "abduccion_pierna": abduccion_pierna,
}
# Los puntos que cada métrica necesita de un lado, para saber si ese lado se ve.
PUNTOS_DE_METRICA = {
    "angulo_rodilla": ("cadera", "rodilla", "tobillo"),
    "angulo_tobillo": ("rodilla", "tobillo", "punta"),
    "inclinacion_pie": ("talon", "punta"),
    "abduccion_pierna": ("cadera", "tobillo"),
}


# ------------------------------------------------------------------------------------------- métricas de cuerpo entero
# Las métricas de arriba miran un lado del cuerpo. Estas necesitan puntos de los dos lados o de la cabeza, así que reciben el
# «cuerpo»: {nombre: [punto lado A | None, punto lado B | None]} más "nariz": punto | None (ver ``puntos_cuerpo``). Devuelven None
# cuando falta algún punto. Los valores que no son ángulos van en **% de una medida del propio cuerpo** (ancho de hombros, largo del
# tronco o de la pierna) para que no dependan de la distancia a la cámara.
NARIZ = 0
OREJAS = (7, 8)


# De perfil el tobillo del lado lejano queda a medias tapado por la otra pierna: medido sobre los videos del repositorio
# (squat2.mp4 y push1.mp4, 12/11/2026) su visibilidad ronda 0,3-0,45, justo bajo el mínimo general, aunque el modelo sigue estimando
# dónde está. Las métricas que comparan los dos tobillos lo aceptan desde este mínimo, siempre que el otro tobillo sí se vea bien
# (lo exige ``REQUERIDOS_CUERPO``). Es otro valor a revisar al calibrar.
VISIBILIDAD_TOBILLO_LEJANO = 0.2
METRICAS_DE_PIES = ("separacion_pies", "separacion_pies_abs", "altura_pie")


def puntos_cuerpo(landmarks, ancho, alto, minimo_tobillo=VISIBILIDAD_MINIMA):
    def punto(indice, minimo=VISIBILIDAD_MINIMA):
        lm = landmarks[indice]
        return (lm.x * ancho, lm.y * alto) if lm.visibility >= minimo else None
    cuerpo = {nombre: [punto(LADOS[0][nombre]), punto(LADOS[1][nombre])] for nombre in LADOS[0]}
    cuerpo["tobillo"] = [punto(LADOS[0]["tobillo"], minimo_tobillo), punto(LADOS[1]["tobillo"], minimo_tobillo)]
    cuerpo["oreja"] = [punto(OREJAS[0]), punto(OREJAS[1])]
    cuerpo["nariz"] = punto(NARIZ)
    return cuerpo


def _distancia(a, b):
    return hypot(a[0] - b[0], a[1] - b[1])


def _lado_con(cuerpo, *nombres):
    """Índice del primer lado que tiene a la vista todos los puntos pedidos, o None."""
    for i in (0, 1):
        if all(cuerpo[n][i] is not None for n in nombres):
            return i
    return None


def _largo_pierna(cuerpo):
    largos = [_distancia(cuerpo["cadera"][i], cuerpo["tobillo"][i]) for i in (0, 1)
              if cuerpo["cadera"][i] is not None and cuerpo["tobillo"][i] is not None]
    return max(largos) if largos and max(largos) > 1e-6 else None


def _hacia_donde_mira(cuerpo, i):
    """+1 si la persona mira hacia la derecha del cuadro, -1 hacia la izquierda (la nariz va delante de la oreja), None si no se sabe."""
    nariz, oreja = cuerpo["nariz"], cuerpo["oreja"][i]
    if nariz is None or oreja is None or nariz[0] == oreja[0]:
        return None
    return 1.0 if nariz[0] > oreja[0] else -1.0


def giro_cabeza(cuerpo):
    """Cuánto se aleja la nariz del centro de los hombros, en % del ancho de hombros. ~0 mirando al frente; sube al girar la cabeza
    hacia cualquiera de los dos lados (sin signo: girar a la izquierda y a la derecha son dos repeticiones). Vista de frente."""
    nariz, (ha, hb) = cuerpo["nariz"], cuerpo["hombro"]
    if nariz is None or ha is None or hb is None or abs(ha[0] - hb[0]) < 1e-6:
        return None
    return 100.0 * abs(nariz[0] - (ha[0] + hb[0]) / 2) / abs(ha[0] - hb[0])


def retraccion_cuello(cuerpo):
    """Cuánto queda la oreja por delante del hombro, en % del largo del tronco (positivo = cabeza adelantada). Baja al llevar la
    barbilla hacia atrás. Vista de perfil. El recorrido real es de pocos centímetros: es la medida más fina de la tabla."""
    i = _lado_con(cuerpo, "oreja", "hombro", "cadera")
    mira = None if i is None else _hacia_donde_mira(cuerpo, i)
    if mira is None:
        return None
    tronco = _distancia(cuerpo["hombro"][i], cuerpo["cadera"][i])
    if tronco < 1e-6:
        return None
    return 100.0 * (cuerpo["oreja"][i][0] - cuerpo["hombro"][i][0]) * mira / tronco


def extension_tronco(cuerpo):
    """Inclinación del tronco (cadera→hombro) respecto de la vertical, en grados con signo: **positiva hacia atrás** (arquea la
    espalda), negativa hacia adelante. Vista de perfil; el «atrás» sale de hacia dónde mira la persona."""
    i = _lado_con(cuerpo, "oreja", "hombro", "cadera")
    mira = None if i is None else _hacia_donde_mira(cuerpo, i)
    if mira is None:
        return None
    hombro, cadera = cuerpo["hombro"][i], cuerpo["cadera"][i]
    adelante = (hombro[0] - cadera[0]) * mira
    alto = cadera[1] - hombro[1]
    return degrees(atan2(-adelante, alto if alto > 1e-6 else 1e-6))


def giro_tronco(cuerpo):
    """Ancho aparente de los hombros en % del largo del tronco. De frente es el ancho real; al girar el tronco los hombros se
    «acortan» en el cuadro y el valor baja (sin signo: girar a cada lado es una repetición). Vista de frente."""
    (ha, hb), (ca, cb) = cuerpo["hombro"], cuerpo["cadera"]
    if None in (ha, hb, ca, cb):
        return None
    tronco = _distancia(((ha[0] + hb[0]) / 2, (ha[1] + hb[1]) / 2), ((ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2))
    if tronco < 1e-6:
        return None
    return 100.0 * abs(ha[0] - hb[0]) / tronco


def separacion_pies(cuerpo):
    """Separación horizontal de los tobillos **con signo** (tobillo A − tobillo B), en % del largo de la pierna. Al caminar de perfil
    cambia de signo en cada paso (el pie que va delante se alterna)."""
    ta, tb = cuerpo["tobillo"]
    pierna = _largo_pierna(cuerpo)
    if ta is None or tb is None or pierna is None:
        return None
    return 100.0 * (ta[0] - tb[0]) / pierna


def separacion_pies_abs(cuerpo):
    """Separación horizontal de los tobillos sin signo, en % del largo de la pierna."""
    valor = separacion_pies(cuerpo)
    return None if valor is None else abs(valor)


def altura_pie(cuerpo):
    """Diferencia de altura entre los dos tobillos, en % del largo de la pierna. ~0 con los dos pies en el suelo; sube al levantar uno."""
    ta, tb = cuerpo["tobillo"]
    pierna = _largo_pierna(cuerpo)
    if ta is None or tb is None or pierna is None:
        return None
    return 100.0 * abs(ta[1] - tb[1]) / pierna


def orientacion(cuerpo):
    """Hacia dónde mira la persona: posición de la nariz respecto de las orejas, con signo, en % del largo del tronco. Positiva mirando
    a la derecha del cuadro, negativa a la izquierda, ~0 de frente o de espaldas. Cambia de signo cada vez que la persona da la vuelta."""
    nariz = cuerpo["nariz"]
    orejas = [o for o in cuerpo["oreja"] if o is not None]
    i = _lado_con(cuerpo, "hombro", "cadera")
    if nariz is None or not orejas or i is None:
        return None
    tronco = _distancia(cuerpo["hombro"][i], cuerpo["cadera"][i])
    if tronco < 1e-6:
        return None
    return 100.0 * (nariz[0] - sum(o[0] for o in orejas) / len(orejas)) / tronco


METRICAS_CUERPO = {
    "giro_cabeza": giro_cabeza,
    "retraccion_cuello": retraccion_cuello,
    "extension_tronco": extension_tronco,
    "giro_tronco": giro_tronco,
    "separacion_pies": separacion_pies,
    "separacion_pies_abs": separacion_pies_abs,
    "altura_pie": altura_pie,
    "orientacion": orientacion,
}
# Puntos que cada métrica de cuerpo pide a la vista, como pares (índice A, índice B): basta uno de cada par; un par (i, i) exige ese punto.
_CABEZA_Y_TRONCO = [(NARIZ, NARIZ), OREJAS, (11, 12), (23, 24)]
_PIES = [(23, 24), (27, 28)]        # una cadera y al menos un tobillo bien vistos; el otro tobillo, desde VISIBILIDAD_TOBILLO_LEJANO
REQUERIDOS_CUERPO = {
    "giro_cabeza": [(NARIZ, NARIZ), (11, 11), (12, 12)],
    "retraccion_cuello": _CABEZA_Y_TRONCO,
    "extension_tronco": _CABEZA_Y_TRONCO,
    "giro_tronco": [(11, 11), (12, 12), (23, 23), (24, 24)],
    "separacion_pies": _PIES,
    "separacion_pies_abs": _PIES,
    "altura_pie": _PIES,
    "orientacion": _CABEZA_Y_TRONCO,
}
_PIERNAS = [(23, 25), (25, 27), (24, 26), (26, 28), (23, 24)]
_TRONCO = [(11, 12), (11, 23), (12, 24), (23, 24)]
SEGMENTOS_CUERPO = {
    "giro_cabeza": [(11, 12), (7, 0), (8, 0)],
    "retraccion_cuello": [(7, 11), (8, 12), (11, 23), (12, 24)],
    "extension_tronco": [(11, 23), (12, 24), (23, 25), (24, 26)],
    "giro_tronco": _TRONCO,
    "separacion_pies": _PIERNAS,
    "separacion_pies_abs": _PIERNAS,
    "altura_pie": _PIERNAS,
    "orientacion": _TRONCO + [(7, 0), (8, 0)],
}
MODOS = ("repeticion", "sostenida", "alternancia", "actividad")
CUENTAS = ("repeticiones", "segundos", "pasos", "vueltas", "minutos")      # = las unidades de dosis de la biblioteca


# ---------------------------------------------------------------------------------------------------------- perfiles
@dataclass(frozen=True)
class Perfil:
    clave: str             # valor de Ejercicios.tipo_evaluacion y de EJERCICIOS_VALIDOS
    nombre: str            # nombre del ejercicio en la biblioteca de Otago (Ejercicios.nombre)
    etiqueta: str          # cómo se llama el movimiento en las pantallas del kinesiólogo
    metrica: str           # clave de METRICAS
    agregacion: str        # cómo se combinan los dos lados: "max", "min" o "media" (solo cuentan los lados visibles)
    sentido: str           # "sube": reposo en el valor bajo y llegada en el alto; "baja": al revés
    reposo: float          # el valor del reposo se considera alcanzado en o más allá de este umbral
    llegada: float         # el valor de llegada se considera alcanzado en o más allá de este umbral
    rango_minimo: float    # recorrido mínimo (grados) para que la repetición no se marque «incompleta»
    vista: str             # "perfil" o "frente": desde dónde debe grabar la cámara
    cue_llegada: str       # lo que se le pide a la persona al llegar al reposo («subir», «bajar»...)
    cue_reposo: str
    supuesto: str          # por qué estos números (siempre una heurística, no una cita)
    calibrado: bool = False
    modo: str = "repeticion"       # uno de MODOS: qué significa «contar» en este ejercicio
    cuenta: str = "repeticiones"   # uno de CUENTAS: en qué unidad sale la cuenta (debe ser la unidad de dosis del ejercicio)
    unidad: str = "°"              # unidad del valor medido ("°" o "%" de una medida del cuerpo)
    por_cuenta: int = 1            # alternancia: cambios de lado por unidad contada; actividad: segundos por unidad contada
    armado: str = "reposo"         # "reposo": hay que partir quieto en el reposo; "visible": basta con verse de cuerpo entero

    @property
    def clave_info(self):
        return {"angulo_rodilla": "angulo_rodilla", "angulo_tobillo": "angulo_tobillo",
                "inclinacion_pie": "inclinacion_pie", "abduccion_pierna": "angulo_abduccion"}.get(self.metrica, self.metrica)

    @property
    def de_cuerpo(self):
        return self.metrica in METRICAS_CUERPO

    @property
    def con_signo(self):
        """En alternancia y actividad el valor cambia de signo: reposo y llegada se comparan en valor absoluto."""
        return self.modo in ("alternancia", "actividad")

    @property
    def puntos_requeridos(self):
        """Pares (lado A, lado B) de landmarks que se piden visibles: al menos uno de cada par (en vista de perfil el lado lejano se tapa)."""
        if self.de_cuerpo:
            return list(REQUERIDOS_CUERPO[self.metrica])
        return [(LADOS[0][n], LADOS[1][n]) for n in PUNTOS_DE_METRICA[self.metrica]]

    def en_reposo(self, valor):
        if self.con_signo:
            return abs(valor) <= self.reposo
        return valor <= self.reposo if self.sentido == "sube" else valor >= self.reposo

    def en_llegada(self, valor):
        if self.con_signo:
            return abs(valor) >= self.llegada
        return valor >= self.llegada if self.sentido == "sube" else valor <= self.llegada

    def lado_de(self, valor):
        """Alternancia: +1 o -1 según a qué lado del cero quedó el valor más allá de la llegada; None si está en la zona muerta."""
        if valor >= self.llegada:
            return 1
        if valor <= -self.llegada:
            return -1
        return None

    def segmentos(self):
        """Segmentos del esqueleto que importan en este ejercicio (para dibujarlos): pares de índices BlazePose."""
        if self.de_cuerpo:
            return list(SEGMENTOS_CUERPO[self.metrica])
        nombres = {"angulo_rodilla": ("cadera", "rodilla", "tobillo"), "angulo_tobillo": ("rodilla", "tobillo", "punta"),
                   "inclinacion_pie": ("tobillo", "talon", "punta"), "abduccion_pierna": ("cadera", "rodilla", "tobillo")}[self.metrica]
        return [(LADOS[i][a], LADOS[i][b]) for i in (0, 1) for a, b in zip(nombres, nombres[1:])]


PERFILES = {p.clave: p for p in (
    Perfil("ankle_pump", "Movimientos del tobillo", "Movimientos del tobillo (sentado)", "angulo_tobillo", "max", "sube",
           reposo=117.0, llegada=128.0, rango_minimo=20.0, vista="perfil", cue_llegada="apuntar", cue_reposo="volver",
           supuesto="Con el modelo «lite» el pie con la punta arriba mide ~112° y apuntado ~138° a 142°: el «neutro de 90°» que se suponía no "
                    "calza (el modelo mide 13° a 25° de más). Ajustado el 28/11/2026 con un video de perfil de cuerpo entero (9 de 9) y otro "
                    "de menor confianza (6 de 6); con ≤100°/≥120° la sesión nunca se armaba. Se sigue el pie que más se mueve (el manual "
                    "pide un pie a la vez). Con el modelo «lite» el punto del pie es el más ruidoso del cuerpo."),
    Perfil("knee_flexion", "Fortalecimiento del posterior de la rodilla", "Flexión de rodilla de pie (posterior del muslo)",
           "angulo_rodilla", "min", "baja", reposo=150.0, llegada=120.0, rango_minimo=40.0, vista="perfil",
           cue_llegada="doblar", cue_reposo="estirar",
           supuesto="De pie la rodilla está cerca de 180°; llevar el talón hacia el glúteo la baja bajo ~100°, pero con el modelo «lite» una "
                    "flexión que se ve de ~90° mide 108° a 120°. Llegada ajustada a ≤120° el 28/11/2026 con 2 videos: 6 de 6 y 12 contadas "
                    "de 11 reales (una maniobra de rodilla hacia adelante, a 111°, también se cuenta); con ≤100° daba 0 de 6 en uno. Es un "
                    "borde sin meseta: con ≤122° ya cuenta de más. Se sigue la rodilla más flexionada (un lado a la vez), igual que la "
                    "extensión de rodilla sigue la más extendida."),
    Perfil("heel_raise", "Elevaciones de talón", "Elevaciones de talón (sobre las puntas)", "inclinacion_pie", "media", "sube",
           reposo=2.0, llegada=6.0, rango_minimo=5.0, vista="perfil", cue_llegada="subir", cue_reposo="bajar",
           supuesto="Con el pie plano la inclinación talón→punta es ~0°; al alzarse sobre las puntas debería superar 20°, pero con el modelo "
                    "«lite» y zapatillas 7 de 11 elevaciones completas no llegaron a 20° (varias no pasaron de ~8°). Ajustado el 28/11/2026 a ≤2°/≥6° con 3 videos de "
                    "perfil (11 de 11 elevaciones). Son valores del tamaño del ruido del modelo: cuentan también levantar las puntillas, que "
                    "mueve el mismo ángulo. Es un ángulo pequeño y sensible al ruido de los puntos del talón y la punta: el que más depende de "
                    "la calibración."),
    Perfil("toe_raise", "Levantar las puntillas de los pies", "Levantar las puntillas (apoyado en los talones)", "inclinacion_pie",
           "media", "baja", reposo=-3.0, llegada=-10.0, rango_minimo=8.0, vista="perfil", cue_llegada="subir", cue_reposo="bajar",
           supuesto="Contraparte de las elevaciones de talón: la punta sube y la inclinación se vuelve negativa. El recorrido es "
                    "corto (el pie es pequeño en el cuadro); el umbral es el más incierto de la tabla."),
    Perfil("knee_bend", "Flexión de rodillas", "Flexión de rodillas (a medio camino)", "angulo_rodilla", "media", "baja",
           reposo=165.0, llegada=145.0, rango_minimo=15.0, vista="perfil", cue_llegada="bajar", cue_reposo="subir",
           supuesto="El manual pide agacharse «a medio camino», hasta que los talones empiezan a levantarse: una flexión corta de rodilla, "
                    "no una sentadilla. Por eso el umbral de llegada es mucho más alto que el de la flexión de rodilla de pie."),
    Perfil("hip_abduction", "Fortalecimiento de la cadera", "Elevación lateral de la pierna (cadera)", "abduccion_pierna", "max",
           "sube", reposo=11.0, llegada=20.0, rango_minimo=12.0, vista="frente", cue_llegada="levantar", cue_reposo="bajar",
           supuesto="De pie con la pierna recta la separación de la vertical es ~0°; llevarla hacia el lado de forma controlada la lleva a "
                    "20° o más (24° a 31° en los videos). Reposo ajustado a ≤11° el 28/11/2026: una mujer mayor de pie, con los pies a la "
                    "anchura de caderas, mide 8° a 10° y con ≤8° contaba 4 de 8; con ≤11° contaron bien 5 videos (8, 5, 3, 5 y 5). Se sigue "
                    "la pierna que más se aleja; se mide de frente, no de perfil."),
    # ---- Agregados el 12/11/2026: los 15 ejercicios que faltaban. Todos SIN CALIBRAR y con una aproximación 2D más débil que los de arriba.
    Perfil("head_turn", "Movimientos de cabeza", "Giro de cabeza (a cada lado)", "giro_cabeza", "media", "sube",
           reposo=9.0, llegada=12.0, rango_minimo=8.0, vista="frente", cue_llegada="girar_cabeza", cue_reposo="al_frente", unidad="%",
           supuesto="Mirando al frente la nariz queda sobre el centro de los hombros; al girar la cabeza se desplaza unos centímetros "
                    "(en los videos 38 % a 47 %). Ajustado el 28/11/2026 a ≤9 %/≥12 % con 4 videos (3, 2, 4 y 1 giros, todos bien): una "
                    "persona quieta de frente marca 7 % a 10 % y con ≤6 % la sesión se armaba tarde o no se armaba. No distingue izquierda "
                    "de derecha: cada giro cuenta una repetición. Si la persona mueve los hombros junto con la cabeza, el valor no sube."),
    Perfil("neck_retraction", "Movimientos del cuello", "Barbilla hacia atrás (cuello)", "retraccion_cuello", "media", "baja",
           reposo=4.0, llegada=0.0, rango_minimo=3.0, vista="perfil", cue_llegada="barbilla_atras", cue_reposo="soltar", unidad="%",
           supuesto="De perfil la oreja queda algo por delante del hombro; al llevar la barbilla hacia atrás retrocede 2 a 4 cm. Es un "
                    "recorrido del orden del ruido del modelo «lite»: el perfil más dudoso de la tabla, puede necesitar otro enfoque."),
    Perfil("back_extension", "Extensión de la espalda", "Extensión de la espalda (de pie)", "extension_tronco", "media", "sube",
           reposo=3.0, llegada=10.0, rango_minimo=7.0, vista="perfil", cue_llegada="arquear", cue_reposo="enderezar",
           supuesto="De pie el tronco está vertical (~0°); al arquear la espalda con las manos en la cintura los hombros se van unos 10° "
                    "o más hacia atrás. El signo sale de hacia dónde mira la persona (nariz delante de la oreja)."),
    Perfil("trunk_rotation", "Movimientos del tronco", "Giro del tronco (a cada lado)", "giro_tronco", "media", "baja",
           reposo=58.0, llegada=50.0, rango_minimo=12.0, vista="frente", cue_llegada="girar_tronco", cue_reposo="al_frente", unidad="%",
           supuesto="De frente el ancho de hombros es ~75 % del largo del tronco; al girar 45° se ve ~0,7 veces más angosto. En 3 videos de "
                    "frente el ancho de pie midió 60 % a 68 % (63 % como máximo en uno, con los brazos al frente), así que con ≥65 % la "
                    "sesión no se armaba. Reposo ajustado a ≥58 % el 28/11/2026: coinciden 3 de 4 videos (el cuarto cuenta 1 de 2). Depende "
                    "de la contextura de cada persona y de la posición de los brazos: es probable que haya que medir el reposo de cada una. "
                    "No distingue izquierda de derecha."),
    Perfil("tandem_stand", "Pararse de talón a puntas de los pies", "Postura de talón a punta (sostenida)", "separacion_pies_abs",
           "media", "sube", reposo=8.0, llegada=15.0, rango_minimo=5.0, vista="perfil", cue_llegada="pie_delante", cue_reposo="mantener",
           unidad="%", modo="sostenida", cuenta="segundos", armado="visible",
           supuesto="De perfil, con los pies juntos los tobillos se superponen (~0 %); con un pie justo delante del otro quedan separados "
                    "cerca de un largo de pie (~25 % de la pierna). Se cuentan los segundos en esa postura. No comprueba que el talón "
                    "toque la punta, ni distingue esta postura de un paso corto detenido."),
    Perfil("one_leg_stand", "Pararse sobre una pierna", "Apoyo en una pierna (sostenido)", "altura_pie", "media", "sube",
           reposo=6.0, llegada=12.0, rango_minimo=6.0, vista="frente", cue_llegada="levantar_pie", cue_reposo="mantener", unidad="%",
           modo="sostenida", cuenta="segundos", armado="visible",
           supuesto="Con los dos pies en el suelo los tobillos están a la misma altura; al levantar un pie unos 10 cm o más la diferencia "
                    "supera el 12 % del largo de la pierna. Se cuentan los segundos con el pie arriba, sin distinguir cuál. Solo de frente: "
                    "de perfil la perspectiva ya separa los tobillos 5 a 15 % (medido en squat2.mp4) y contaría segundos que no son."),
    Perfil("side_walk", "Caminar hacia los lados", "Pasos hacia el lado", "separacion_pies_abs", "media", "sube",
           reposo=30.0, llegada=45.0, rango_minimo=15.0, vista="frente", cue_llegada="paso_al_lado", cue_reposo="juntar", unidad="%",
           cuenta="pasos",
           supuesto="De frente, de pie los tobillos están a ~25 % del largo de la pierna; un paso hacia el lado los separa a más del 45 % y "
                    "al juntar el otro pie vuelven. Cada abrir y juntar es un paso. Hay que caminar a lo ancho del cuadro."),
    Perfil("walk_backward", "Caminar hacia atrás", "Pasos hacia atrás", "separacion_pies", "media", "sube",
           reposo=8.0, llegada=18.0, rango_minimo=10.0, vista="perfil", cue_llegada="paso", cue_reposo="paso", unidad="%",
           modo="alternancia", cuenta="pasos",
           supuesto="De perfil, en cada paso el pie que va delante se alterna y la separación de los tobillos cambia de signo. Cuenta "
                    "pasos; **no comprueba que sean hacia atrás** (el motor no sabe hacia dónde avanza la persona)."),
    Perfil("tandem_walk", "Caminar de talón a puntas de los pies", "Pasos de talón a punta", "separacion_pies", "media", "sube",
           reposo=6.0, llegada=12.0, rango_minimo=6.0, vista="perfil", cue_llegada="paso", cue_reposo="paso", unidad="%",
           modo="alternancia", cuenta="pasos",
           supuesto="Igual que caminar, con pasos de un largo de pie (~25 % de la pierna): el umbral es más bajo. No comprueba que el "
                    "talón toque la punta del otro pie."),
    Perfil("tandem_walk_backward", "Caminar hacia atrás de talón a puntas de los pies", "Pasos de talón a punta hacia atrás",
           "separacion_pies", "media", "sube", reposo=6.0, llegada=12.0, rango_minimo=6.0, vista="perfil", cue_llegada="paso",
           cue_reposo="paso", unidad="%", modo="alternancia", cuenta="pasos",
           supuesto="Mismos números que los pasos de talón a punta hacia adelante: el motor cuenta pasos sin saber el sentido."),
    Perfil("heel_walk", "Caminar con el talón", "Pasos sobre los talones", "separacion_pies", "media", "sube",
           reposo=6.0, llegada=10.0, rango_minimo=8.0, vista="perfil", cue_llegada="paso", cue_reposo="paso", unidad="%",
           modo="alternancia", cuenta="pasos",
           supuesto="Pasos más cortos que al caminar normal: en el video un paso corto llegó solo a 9 %, bajo el ±15 % anterior, y se "
                    "perdían 2 de 8. Llegada ajustada a ≥±10 % el 28/11/2026 (8 de 8; con ≥±11 % vuelve a perder 2) y reposo a ≤±6 % para "
                    "que quien ya camina no arme la sesión (el conteo es el mismo entre ±4 % y ±8 %). Un solo video de "
                    "demostración. Cuenta pasos; **no comprueba que la punta vaya levantada** (la inclinación de un pie en movimiento es "
                    "demasiado ruidosa con el modelo «lite»)."),
    Perfil("toe_walk", "Caminar de puntas de los pies", "Pasos sobre las puntas", "separacion_pies", "media", "sube",
           reposo=6.0, llegada=10.0, rango_minimo=8.0, vista="perfil", cue_llegada="paso", cue_reposo="paso", unidad="%",
           modo="alternancia", cuenta="pasos",
           supuesto="Pasos más cortos que al caminar normal: algunos pasos no llegaban a ±15 % (uno marcó 14,6 %). Llegada ajustada a "
                    "≥±10 % el 28/11/2026 con 2 videos de demostración: de 3 de 6 y 5 de 7 pasa a 5 de 6 y 7 de 7; reposo a ≤±6 % para "
                    "que quien ya camina no arme la sesión (el conteo es el mismo entre ±4 % y ±8 %). Cuenta pasos; "
                    "**no comprueba que el talón vaya levantado**."),
    Perfil("figure_eight", "Caminar y dar la vuelta", "Caminar en ocho (vueltas)", "orientacion", "media", "sube",
           reposo=5.0, llegada=10.0, rango_minimo=5.0, vista="perfil", cue_llegada="seguir", cue_reposo="seguir", unidad="%",
           modo="alternancia", cuenta="vueltas", por_cuenta=2, armado="visible",
           supuesto="Vista de lado, quien recorre un ocho mira hacia un lado del cuadro y luego hacia el otro: dos cambios de orientación "
                    "son una vuelta completa. Exige que todo el recorrido quepa en el cuadro; si la persona sale, la vuelta en curso se pierde."),
    Perfil("stair_step", "Caminar en escalones", "Subir y bajar escalones", "angulo_rodilla", "min", "baja",
           reposo=155.0, llegada=125.0, rango_minimo=25.0, vista="perfil", cue_llegada="subir", cue_reposo="estirar", cuenta="pasos",
           supuesto="Al subir un escalón la rodilla que sube se dobla bajo 125° y vuelve a estirarse: cada doblar y estirar es un paso. "
                    "El pasamanos o la baranda pueden tapar las piernas; ejercicio avanzado que el manual pide hacer con apoyo."),
    Perfil("walking_plan", "Plan de caminata", "Caminata (minutos caminando)", "separacion_pies", "media", "sube",
           reposo=8.0, llegada=18.0, rango_minimo=10.0, vista="perfil", cue_llegada="seguir", cue_reposo="seguir", unidad="%",
           modo="actividad", cuenta="minutos", por_cuenta=60, armado="visible",
           supuesto="Suma el tiempo en que se siguen detectando pasos (el último hace menos de 3 s) y lo informa en minutos. Solo sirve "
                    "si la persona camina a la vista de la cámara (de un lado a otro, o marchando en el lugar); la caminata al aire libre "
                    "del manual queda fuera de su alcance."),
)}

# Ejercicios de la biblioteca que el motor mide con sus procesadores propios (anteriores a esta tabla), para completar el inventario.
PROCESADORES_PROPIOS = {
    "sit_to_stand": "Sentarse y pararse",
    "knee_extension": "Fortalecimiento del frente de la rodilla",
}

# Ejercicios de Otago que NO se miden con la cámara, con el motivo. Desde el 12/11/2026 está vacío: los 23 tienen un perfil o un
# procesador propio. Se conserva porque el inventario (pruebas y documento de calibración) se arma con él.
SIN_MEDICION_POR_CAMARA = {}

VENTANA_ACTIVIDAD_MS = 3000     # modo actividad: se sigue «caminando» mientras el último paso tenga menos de esto
SALTO_MAXIMO_MS = 500           # sostenida/actividad: entre dos cuadros no se suma más que esto (un corte no regala segundos)


def cuenta_de(clave):
    """Unidad en que el motor cuenta el ejercicio ``clave`` («repeticiones» para los procesadores propios), o None si no lo conoce."""
    if clave in PERFILES:
        return PERFILES[clave].cuenta
    return "repeticiones" if clave in ("squat", "pushup", *PROCESADORES_PROPIOS) else None


def medir(perfil, landmarks, ancho, alto):
    """Valor del perfil en un cuadro: ``(valor, [valor lado A, valor lado B])``. Las métricas de cuerpo entero no tienen valor por lado."""
    if perfil.de_cuerpo:
        minimo = VISIBILIDAD_TOBILLO_LEJANO if perfil.metrica in METRICAS_DE_PIES else VISIBILIDAD_MINIMA
        return METRICAS_CUERPO[perfil.metrica](puntos_cuerpo(landmarks, ancho, alto, minimo)), [None, None]
    return evaluar(perfil, [puntos_visibles_de_lado(perfil, landmarks, i, ancho, alto) for i in (0, 1)])


def evaluar(perfil, puntos_por_lado):
    """Valor del perfil a partir de los puntos de cada lado.

    ``puntos_por_lado`` es una lista de dos diccionarios (o None si ese lado no se ve) con las coordenadas (x, y) en píxeles de los
    puntos que la métrica necesita. Devuelve ``(valor_agregado, [valor_lado_A, valor_lado_B])`` — ``None`` en el lado que no se pudo
    calcular — o ``(None, [None, None])`` si no se ve ningún lado."""
    metrica = METRICAS[perfil.metrica]
    por_lado = [metrica(p) if p is not None else None for p in puntos_por_lado]
    validos = [v for v in por_lado if v is not None]
    if not validos:
        return None, por_lado
    if perfil.agregacion == "max":
        valor = max(validos)
    elif perfil.agregacion == "min":
        valor = min(validos)
    else:
        valor = sum(validos) / len(validos)
    return valor, por_lado


def puntos_visibles_de_lado(perfil, landmarks, indice_lado, ancho, alto):
    """Diccionario {nombre: (x_px, y_px)} de los puntos que la métrica necesita de un lado, o None si alguno no supera la visibilidad."""
    puntos = {}
    for nombre in PUNTOS_DE_METRICA[perfil.metrica]:
        lm = landmarks[LADOS[indice_lado][nombre]]
        if lm.visibility < VISIBILIDAD_MINIMA:
            return None
        puntos[nombre] = (lm.x * ancho, lm.y * alto)
    return puntos


# ----------------------------------------------------------------------------------------------- calibración (puras)
def percentil(valores, q):
    """Percentil ``q`` (0-100) por interpolación lineal; no usa numpy para poder probarse y usarse sin dependencias."""
    if not valores:
        raise ValueError("sin valores")
    ordenados = sorted(valores)
    pos = (len(ordenados) - 1) * q / 100.0
    i = int(pos)
    j = min(i + 1, len(ordenados) - 1)
    return ordenados[i] + (ordenados[j] - ordenados[i]) * (pos - i)


def sugerir_umbrales(perfil, valores, rangos_por_repeticion=()):
    """Umbrales sugeridos a partir de lo observado con personas (``valores``: el ángulo del ejercicio en los cuadros armados).

    Toma como extremos los percentiles 10 y 90 (para no seguir un cuadro con ruido) y pone el reposo y la llegada a un cuarto del
    recorrido desde cada extremo: así hay histéresis (no se cuenta dos veces por ruido en el umbral) y el recorrido exigido es la mitad
    del observado. Es una **sugerencia para que una persona la revise**, no un valor para aplicar a ciegas."""
    if perfil.con_signo:      # el valor oscila alrededor de cero: se calibra su tamaño, no su signo
        valores = [abs(v) for v in valores]
    bajo, alto = percentil(valores, 10), percentil(valores, 90)
    recorrido = alto - bajo
    if perfil.sentido == "sube":
        reposo, llegada = bajo + 0.25 * recorrido, alto - 0.25 * recorrido
    else:
        reposo, llegada = alto - 0.25 * recorrido, bajo + 0.25 * recorrido
    sugerido = {"reposo": round(reposo, 1), "llegada": round(llegada, 1), "recorrido_observado": round(recorrido, 1)}
    if rangos_por_repeticion:
        sugerido["rango_minimo"] = round(0.6 * percentil(list(rangos_por_repeticion), 50), 1)
    return sugerido


LECTURA_METRICA = {
    "angulo_rodilla": "ángulo de la rodilla", "angulo_tobillo": "ángulo del tobillo", "inclinacion_pie": "inclinación del pie",
    "abduccion_pierna": "separación de la pierna de la vertical", "giro_cabeza": "desvío de la nariz (% del ancho de hombros)",
    "retraccion_cuello": "adelanto de la oreja (% del tronco)", "extension_tronco": "inclinación del tronco hacia atrás",
    "giro_tronco": "ancho de hombros (% del tronco)", "separacion_pies": "separación de los tobillos con signo (% de la pierna)",
    "separacion_pies_abs": "separación de los tobillos (% de la pierna)", "altura_pie": "desnivel entre tobillos (% de la pierna)",
    "orientacion": "hacia dónde mira (nariz respecto de las orejas, % del tronco)",
}
LECTURA_MODO = {"repeticion": "ir y volver", "sostenida": "tiempo en la postura", "alternancia": "cambios de lado",
                "actividad": "tiempo con pasos"}


def tabla_markdown():
    """Tabla de parámetros de todos los perfiles, para ``docs/calibracion_otago.md`` (una prueba comprueba que coincida)."""
    filas = ["| Clave | Ejercicio (biblioteca) | Qué se mide | Cómo cuenta | Cuenta | Vista | Reposo | Llegada | Recorrido mín. | Calibrado |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for p in PERFILES.values():
        signo = "≤" if p.sentido == "sube" else "≥"
        meta = "≥" if p.sentido == "sube" else "≤"
        u = p.unidad if p.unidad == "°" else " %"
        pre = "±" if p.con_signo else ""
        filas.append(f"| `{p.clave}` | {p.nombre} | {LECTURA_METRICA[p.metrica]} | {LECTURA_MODO[p.modo]} | {p.cuenta} | {p.vista} | "
                     f"{signo} {pre}{p.reposo:g}{u} | {meta} {pre}{p.llegada:g}{u} | {p.rango_minimo:g}{u} | {'sí' if p.calibrado else '**no**'} |")
    return "\n".join(filas)
