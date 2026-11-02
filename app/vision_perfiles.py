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

Qué NO se mide con la cámara (y por qué) está en ``SIN_MEDICION_POR_CAMARA``: son ejercicios que una sola cámara 2D no resuelve de
forma fiable con el motor actual.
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

    @property
    def clave_info(self):
        return {"angulo_rodilla": "angulo_rodilla", "angulo_tobillo": "angulo_tobillo",
                "inclinacion_pie": "inclinacion_pie", "abduccion_pierna": "angulo_abduccion"}[self.metrica]

    @property
    def puntos_requeridos(self):
        """Pares (lado A, lado B) de landmarks que se piden visibles: al menos uno de cada par (en vista de perfil el lado lejano se tapa)."""
        return [(LADOS[0][n], LADOS[1][n]) for n in PUNTOS_DE_METRICA[self.metrica]]

    def en_reposo(self, valor):
        return valor <= self.reposo if self.sentido == "sube" else valor >= self.reposo

    def en_llegada(self, valor):
        return valor >= self.llegada if self.sentido == "sube" else valor <= self.llegada

    def segmentos(self):
        """Segmentos del esqueleto que importan en este ejercicio (para dibujarlos): pares de índices BlazePose."""
        nombres = {"angulo_rodilla": ("cadera", "rodilla", "tobillo"), "angulo_tobillo": ("rodilla", "tobillo", "punta"),
                   "inclinacion_pie": ("tobillo", "talon", "punta"), "abduccion_pierna": ("cadera", "rodilla", "tobillo")}[self.metrica]
        return [(LADOS[i][a], LADOS[i][b]) for i in (0, 1) for a, b in zip(nombres, nombres[1:])]


PERFILES = {p.clave: p for p in (
    Perfil("ankle_pump", "Movimientos del tobillo", "Movimientos del tobillo (sentado)", "angulo_tobillo", "max", "sube",
           reposo=100.0, llegada=120.0, rango_minimo=20.0, vista="perfil", cue_llegada="apuntar", cue_reposo="volver",
           supuesto="El pie en neutro forma ~90° con la pierna; apuntarlo hacia abajo lo lleva sobre 120°. Se sigue el pie que más se mueve "
                    "(el manual pide un pie a la vez). Con el modelo «lite» el punto del pie es el más ruidoso del cuerpo."),
    Perfil("knee_flexion", "Fortalecimiento del posterior de la rodilla", "Flexión de rodilla de pie (posterior del muslo)",
           "angulo_rodilla", "min", "baja", reposo=150.0, llegada=100.0, rango_minimo=40.0, vista="perfil",
           cue_llegada="doblar", cue_reposo="estirar",
           supuesto="De pie la rodilla está cerca de 180°; llevar el talón hacia el glúteo la baja bajo 100°. Se sigue la rodilla más "
                    "flexionada (un lado a la vez), igual que la extensión de rodilla sigue la más extendida."),
    Perfil("heel_raise", "Elevaciones de talón", "Elevaciones de talón (sobre las puntas)", "inclinacion_pie", "media", "sube",
           reposo=8.0, llegada=20.0, rango_minimo=12.0, vista="perfil", cue_llegada="subir", cue_reposo="bajar",
           supuesto="Con el pie plano la inclinación talón→punta es ~0°; al alzarse sobre las puntas supera 20°. Es un ángulo pequeño y "
                    "sensible al ruido de los puntos del talón y la punta: el que más depende de la calibración."),
    Perfil("toe_raise", "Levantar las puntillas de los pies", "Levantar las puntillas (apoyado en los talones)", "inclinacion_pie",
           "media", "baja", reposo=-3.0, llegada=-10.0, rango_minimo=8.0, vista="perfil", cue_llegada="subir", cue_reposo="bajar",
           supuesto="Contraparte de las elevaciones de talón: la punta sube y la inclinación se vuelve negativa. El recorrido es "
                    "corto (el pie es pequeño en el cuadro); el umbral es el más incierto de la tabla."),
    Perfil("knee_bend", "Flexión de rodillas", "Flexión de rodillas (a medio camino)", "angulo_rodilla", "media", "baja",
           reposo=165.0, llegada=145.0, rango_minimo=15.0, vista="perfil", cue_llegada="bajar", cue_reposo="subir",
           supuesto="El manual pide agacharse «a medio camino», hasta que los talones empiezan a levantarse: una flexión corta de rodilla, "
                    "no una sentadilla. Por eso el umbral de llegada es mucho más alto que el de la flexión de rodilla de pie."),
    Perfil("hip_abduction", "Fortalecimiento de la cadera", "Elevación lateral de la pierna (cadera)", "abduccion_pierna", "max",
           "sube", reposo=8.0, llegada=20.0, rango_minimo=12.0, vista="frente", cue_llegada="levantar", cue_reposo="bajar",
           supuesto="De pie con la pierna recta la separación de la vertical es ~0°; llevarla hacia el lado de forma controlada la lleva a "
                    "20° o más. Se sigue la pierna que más se aleja; se mide de frente, no de perfil."),
)}

# Ejercicios de la biblioteca que el motor mide con sus procesadores propios (anteriores a esta tabla), para completar el inventario.
PROCESADORES_PROPIOS = {
    "sit_to_stand": "Sentarse y pararse",
    "knee_extension": "Fortalecimiento del frente de la rodilla",
}

# Ejercicios de Otago que NO se miden con la cámara, con el motivo. «Sin cámara» no es «sin dosis»: siguen en la biblioteca y en las
# cápsulas, y se hacen por tiempo o se declaran (el kinesiólogo ve que se hicieron, no cuántas repeticiones salieron bien).
SIN_MEDICION_POR_CAMARA = {
    "Movimientos de cabeza": "El giro de la cabeza no tiene una medida con signo fiable en un cuadro 2D con el modelo lite (la nariz y las orejas se tapan al girar).",
    "Movimientos del cuello": "El movimiento es un repliegue de la barbilla hacia atrás: casi todo ocurre en profundidad y una cámara 2D no lo ve.",
    "Extensión de la espalda": "Arquear la espalda hacia atrás no se distingue de inclinarse con un ángulo sin signo; haría falta saber hacia dónde mira la persona.",
    "Movimientos del tronco": "El giro del tronco se ve de frente como un acortamiento del ancho de los hombros, sin saber hacia qué lado gira ni cuánto.",
    "Pararse de talón a puntas de los pies": "Es una postura que se sostiene (segundos), no una repetición: la app solo evalúa por cámara los ejercicios por repeticiones.",
    "Pararse sobre una pierna": "Es una postura que se sostiene (segundos), no una repetición: la app solo evalúa por cámara los ejercicios por repeticiones.",
    "Caminar hacia los lados": "Se mide en pasos y la cámara de un puesto fijo no sigue a quien camina; los pasos de lado no se distinguen de frente.",
    "Caminar hacia atrás": "Se mide en pasos; un cuadro 2D no distingue caminar hacia atrás de hacia adelante.",
    "Caminar de talón a puntas de los pies": "Se mide en pasos y exige ver que un pie quede en línea con el otro, algo que se pierde con la profundidad.",
    "Caminar hacia atrás de talón a puntas de los pies": "Se mide en pasos y combina las dos dificultades anteriores.",
    "Caminar con el talón": "Se mide en pasos y exige distinguir el apoyo del talón de la punta en un pie en movimiento.",
    "Caminar de puntas de los pies": "Se mide en pasos y exige distinguir el apoyo de la punta del talón en un pie en movimiento.",
    "Caminar y dar la vuelta": "Es un recorrido en forma de ocho: la persona sale del cuadro de una cámara fija.",
    "Caminar en escalones": "Ejercicio avanzado en escalera: exige otro encuadre y supervisión presencial.",
    "Plan de caminata": "Son minutos de caminata fuera del alcance de la cámara; se declara.",
}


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


def tabla_markdown():
    """Tabla de parámetros de todos los perfiles, para ``docs/calibracion_otago.md`` (una prueba comprueba que coincida)."""
    filas = ["| Clave | Ejercicio (biblioteca) | Qué se mide | Lados | Vista | Reposo | Llegada | Recorrido mín. | Calibrado |",
             "|---|---|---|---|---|---|---|---|---|"]
    lectura = {"angulo_rodilla": "ángulo de la rodilla", "angulo_tobillo": "ángulo del tobillo",
               "inclinacion_pie": "inclinación del pie", "abduccion_pierna": "separación de la pierna de la vertical"}
    agregacion = {"max": "el mayor", "min": "el menor", "media": "promedio"}
    for p in PERFILES.values():
        signo = "≤" if p.sentido == "sube" else "≥"
        meta = "≥" if p.sentido == "sube" else "≤"
        filas.append(f"| `{p.clave}` | {p.nombre} | {lectura[p.metrica]} | {agregacion[p.agregacion]} | {p.vista} | "
                     f"{signo} {p.reposo:g}° | {meta} {p.llegada:g}° | {p.rango_minimo:g}° | {'sí' if p.calibrado else '**no**'} |")
    return "\n".join(filas)
