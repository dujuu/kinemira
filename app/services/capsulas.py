"""Reglas de las capsulas de entrenamiento (sin Flask ni base de datos).

Una capsula es una secuencia ordenada de ejercicios de la biblioteca con su dosis. Aqui viven el
calculo de la duracion estimada, la dosis propuesta al agregar un ejercicio, las operaciones de
orden y la validacion contra el catalogo; el guardado transaccional lo hace la base (funcion SQL).

DURACION ESTIMADA. No se pide: se calcula. Los tiempos por unidad salen del manual de Otago cuando
el manual los da y, cuando no, son marcadores EXPLICITOS a validar con el kinesiologo (ver
``PENDIENTE_VALIDAR``); mientras la estimacion use alguno, se muestra como aproximada.
"""

from dataclasses import dataclass

# --- Tiempos que da el manual (Campbell y Robertson, ACC 2007, «prescription technique»): la fuerza se
# hace despacio, «dos a tres segundos para levantar y cuatro a cinco para bajar»; se toma el punto medio.
SEGUNDOS_REPETICION_FUERZA = 2.5 + 4.5
# --- Unidades que son tiempo en si mismas: exactas.
SEGUNDOS_POR_SEGUNDO = 1.0
SEGUNDOS_POR_MINUTO = 60.0
# --- Marcadores [PENDIENTE: validar con el kinesiologo]: el manual no da un tiempo para estas unidades.
SEGUNDOS_REPETICION_OTRA = 3.0   # repeticion de flexibilidad o equilibrio (p. ej. sentarse y pararse)
SEGUNDOS_PASO = 1.0
SEGUNDOS_VUELTA = 15.0           # una vuelta completa en forma de ocho
PENDIENTE_VALIDAR = ("repeticiones_otras", "pasos", "vueltas")

CAMPOS_DOSIS = ("series", "cantidad", "descanso_seg", "nivel", "apoyo", "tobillera_kg")


@dataclass(frozen=True)
class Duracion:
    segundos: float
    aproximada: bool

    @property
    def minutos(self):
        """Minutos redondeados hacia arriba (al menos 1 si hay algo que hacer)."""
        return 0 if self.segundos <= 0 else max(1, int(-(-self.segundos // 60)))


def _tiempo_por_unidad(ejercicio):
    """``(segundos por unidad, es_pendiente)`` segun la unidad y la categoria del ejercicio."""
    unidad = ejercicio.get("unidad_dosis") or "repeticiones"
    if unidad == "segundos":
        return SEGUNDOS_POR_SEGUNDO, False
    if unidad == "minutos":
        return SEGUNDOS_POR_MINUTO, False
    if unidad == "pasos":
        return SEGUNDOS_PASO, True
    if unidad == "vueltas":
        return SEGUNDOS_VUELTA, True
    if ejercicio.get("tipo") == "fortalecimiento":
        return SEGUNDOS_REPETICION_FUERZA, False
    return SEGUNDOS_REPETICION_OTRA, True


TOPE_CUENTA = 10 ** 6    # texto a medio escribir que aun no pasa la validacion: un numero de 400 cifras hacia fallar (500) la estimacion


def _n(valor):
    """Entero no negativo desde texto o numero; lo que no se entiende cuenta como 0."""
    return min(max(_entero(valor) or 0, 0), TOPE_CUENTA)


def fila_a_item(fila):
    """Fila del formulario (texto crudo, nombres del HTML) -> item con los nombres de la base."""
    return {"fk_id_ejercicio": fila.get("fkIdEjercicio"), "series": fila.get("series"),
            "cantidad": fila.get("cantidad"), "descanso_seg": fila.get("descanso")}


def duracion_item(item, ejercicio):
    """``(segundos, aproximada)`` de un ejercicio de la capsula: series de trabajo (por cada lado si
    corresponde) mas el descanso entre series. Tolera texto a medio escribir (cuenta como 0)."""
    por_unidad, pendiente = _tiempo_por_unidad(ejercicio)
    series = _n(item.get("series"))
    cantidad = _n(item.get("cantidad"))
    descanso = _n(item.get("descanso_seg"))
    lados = 2 if ejercicio.get("por_lado") else 1
    trabajo = series * cantidad * por_unidad * lados
    return trabajo + max(series - 1, 0) * descanso, pendiente


def duracion_estimada(items, catalogo):
    """Duracion total de la capsula; ``catalogo`` = ``{id_ejercicio: ejercicio}``. No incluye el
    tiempo de pasar de un ejercicio al siguiente."""
    total, aproximada = 0.0, False
    for item in items:
        ejercicio = catalogo.get(_entero(item.get("fk_id_ejercicio")))
        if not ejercicio:
            continue
        segundos, pendiente = duracion_item(item, ejercicio)
        total += segundos
        aproximada = aproximada or (pendiente and segundos > 0)
    return Duracion(total, aproximada)


def duracion_texto(duracion):
    if duracion.segundos <= 0:
        return "—"
    return f"{'≈ ' if duracion.aproximada else ''}{duracion.minutos} min"


def _entero(valor):
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


def niveles_por_ejercicio(filas_niveles):
    """``{id_ejercicio: {'A': fila, ...}}`` a partir de las filas de EjercicioNiveles."""
    mapa = {}
    for fila in filas_niveles:
        mapa.setdefault(fila["fk_id_ejercicio"], {})[str(fila["nivel"]).strip()] = fila
    return mapa


def dosis_por_defecto(ejercicio, niveles, nivel=""):
    """Dosis propuesta al agregar un ejercicio. Con un nivel de la Tabla 4 de Otago se toma de ahi
    (cantidad, series y apoyo); si no, la cantidad habitual del ejercicio. El peso de la tobillera
    nunca se propone: lo fija el kinesiologo segun la persona (el manual lo evalua individualmente)."""
    fila = niveles.get(nivel) if nivel else None
    return {
        "series": str(fila["series"]) if fila else "1",
        "cantidad": str(fila["cantidad"]) if fila else str(ejercicio.get("cantidad_base") or ""),
        "descanso_seg": str(ejercicio.get("descanso_base_seg") or 0),
        "nivel": nivel if fila else "",
        "apoyo": (fila.get("apoyo") or "") if fila else "",
        "tobillera_kg": "",
    }


def quitar(items, indice):
    if not 0 <= indice < len(items):
        return list(items)
    return items[:indice] + items[indice + 1:]


def mover(items, indice, direccion):
    """Sube o baja un ejercicio una posicion; en los extremos no hace nada."""
    destino = indice - 1 if direccion == "subir" else indice + 1
    if not (0 <= indice < len(items) and 0 <= destino < len(items)) or direccion not in ("subir", "bajar"):
        return list(items)
    copia = list(items)
    copia[indice], copia[destino] = copia[destino], copia[indice]
    return copia


def errores_contra_catalogo(items, catalogo, niveles):
    """Reglas que el formulario no puede ver: ``{indice: {campo: mensaje}}``.

    El ejercicio debe seguir en la biblioteca; el nivel debe ser uno de los que la Tabla 4 define para ese
    ejercicio; la pesa de tobillo solo aplica a ejercicios que la usan."""
    errores = {}
    for i, item in enumerate(items):
        id_ejercicio = _entero(item.get("fkIdEjercicio"))
        ejercicio = catalogo.get(id_ejercicio)
        if ejercicio is None:
            errores[i] = {"fkIdEjercicio": "Ese ejercicio ya no está en la biblioteca."}
            continue
        nivel = (item.get("nivel") or "").strip()
        if nivel and nivel not in niveles.get(id_ejercicio, {}):
            errores.setdefault(i, {})["nivel"] = "Ese nivel no existe para este ejercicio."
        if str(item.get("tobillera") or "").strip() and not ejercicio.get("usa_tobillera"):
            errores.setdefault(i, {})["tobillera"] = "Este ejercicio no usa pesa de tobillo."
    return errores
