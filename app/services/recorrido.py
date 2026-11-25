"""Plan del recorrido de una capsula para la persona mayor (sin Flask ni base de datos).

Convierte los ejercicios de una capsula en PASOS que la pantalla puede conducir, y calcula en cual va la persona
segun lo que ya hizo hoy. Hay tres tipos de paso, porque el motor de vision solo cuenta algunos ejercicios:

* ``camara``    el motor cuenta (repeticiones, pasos, vueltas, o los segundos o minutos que la persona pasa haciendo el
                ejercicio) y el paso termina al llegar al objetivo;
* ``tiempo``    una cuenta regresiva (ejercicios en segundos o minutos que el motor no mide);
* ``declarado`` la persona pulsa «Terminé» (pasos, vueltas, repeticiones que el motor no cuenta).

El resultado de cada tipo se guarda distinguido (``medicion``): lo que midio el sistema nunca se mezcla con lo que
dijo la persona. Toda la redaccion es en lenguaje corriente.
"""

from app import vision_perfiles

MEDICION_POR_TIPO = {"camara": "camara", "tiempo": "tiempo", "declarado": "declarada"}

_PALABRA_UNIDAD = {"repeticiones": "veces", "segundos": "segundos", "pasos": "pasos", "minutos": "minutos", "vueltas": "vueltas"}
_APOYO_TEXTO = {
    "con_apoyo": "Con apoyo", "sin_apoyo": "Sin apoyo", "ayuda_de_marcha": "Con tu ayuda para caminar",
    "dos_manos": "Con las dos manos", "una_mano": "Con una mano",
}
EXTENSION_DESCANSO_SEG = 30     # lo que suma «Más tiempo»
MAX_EXTENSIONES = 3             # veces que se puede pedir (decision de Juan, 23/10)


def tipo_de_paso(ejercicio):
    """``camara`` si el motor sabe contarlo **en la unidad en que se dosifica** (un movimiento que cuenta repeticiones no sirve
    para un ejercicio en segundos); ``tiempo`` si se mide en segundos o minutos; ``declarado`` en cualquier otro caso."""
    unidad = ejercicio.get("unidad_dosis") or "repeticiones"
    if ejercicio.get("tipo_evaluacion") and vision_perfiles.cuenta_de(ejercicio["tipo_evaluacion"]) == unidad:
        return "camara"
    if unidad in ("segundos", "minutos"):
        return "tiempo"
    return "declarado"


def _entero(valor, defecto=0):
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto


def texto_dosis(paso):
    """«10 veces de cada lado · 2 series», sin vocabulario tecnico."""
    partes = [f"{paso['cantidad']} {_PALABRA_UNIDAD.get(paso['unidad'], paso['unidad'])}"
              + (" de cada lado" if paso["lados"] == 2 else "")]
    if paso["series"] > 1:
        partes.append(f"{paso['series']} series")
    return " · ".join(partes)


def instrucciones_de(ejercicio):
    """Las instrucciones del ejercicio, una por linea."""
    return [linea.strip() for linea in str(ejercicio.get("descripcion") or "").splitlines() if linea.strip()]


def video_de(ejercicio, existe):
    """Ruta (relativa a ``static``) del video del ejercicio, o None.

    Solo sirven archivos propios de ``static/videos``: la politica de seguridad no deja reproducir direcciones de
    otros sitios, y un video que no existe no debe romper el recorrido. ``existe(ruta)`` dice si el archivo esta."""
    bruto = str(ejercicio.get("link_video") or "").strip()
    if not bruto or "://" in bruto or bruto.startswith("//") or ".." in bruto:
        return None
    ruta = bruto.lstrip("/")
    if ruta.startswith("static/"):
        ruta = ruta[len("static/"):]
    if not ruta.startswith("videos/"):
        ruta = f"videos/{ruta}"
    return ruta if existe(ruta) else None


def armar(items, catalogo, niveles, existe_video=lambda ruta: False):
    """Pasos del recorrido, en el orden de la capsula. ``catalogo`` = ``{id: ejercicio}``; ``niveles`` no se usa aun
    para texto pero se recibe para mostrar el nivel. Un ejercicio que ya no esta en la biblioteca se omite."""
    pasos = []
    for item in items:
        ejercicio = catalogo.get(item.get("fk_id_ejercicio"))
        if not ejercicio:
            continue
        tipo = tipo_de_paso(ejercicio)
        cantidad = _entero(item.get("cantidad"), 1)
        lados = 2 if ejercicio.get("por_lado") else 1
        paso = {
            "indice": len(pasos), "id_item": item.get("id"), "id_ejercicio": ejercicio["id"],
            "nombre": ejercicio["nombre"], "tipo": tipo, "medicion": MEDICION_POR_TIPO[tipo],
            "unidad": ejercicio.get("unidad_dosis") or "repeticiones", "cantidad": cantidad, "lados": lados,
            # Con camara el motor cuenta el movimiento sin saber de que lado es: el objetivo es el total de ambos lados
            # (en la unidad del ejercicio: repeticiones, pasos, vueltas, segundos o minutos).
            "objetivo_camara": cantidad * lados if tipo == "camara" else None,
            "series": max(_entero(item.get("series"), 1), 1), "descanso_seg": _entero(item.get("descanso_seg"), 0),
            "nivel": (item.get("nivel") or "").strip() or None, "apoyo": item.get("apoyo") or None,
            "apoyo_texto": _APOYO_TEXTO.get(item.get("apoyo")), "tobillera_kg": item.get("tobillera_kg"),
            "usa_tobillera": bool(ejercicio.get("usa_tobillera")),
            "tipo_evaluacion": ejercicio.get("tipo_evaluacion"),
            "instrucciones": instrucciones_de(ejercicio), "video": video_de(ejercicio, existe_video),
        }
        paso["dosis_texto"] = texto_dosis(paso)
        pasos.append(paso)
    return pasos


def serie_completa(registro):
    """Una serie guardada cuenta como hecha si se completo: por tiempo o declarada siempre (solo se guardan al terminar);
    con camara, si el motor conto al menos las repeticiones que se pedian (una serie cortada a medias se guarda,
    pero no cuenta como hecha)."""
    if registro.get("medicion") in ("tiempo", "declarada"):
        return True
    objetivo = registro.get("repeticiones_objetivo")
    return objetivo is not None and (registro.get("repeticiones") or 0) >= objetivo


def con_progreso(pasos, registros_de_hoy):
    """``(pasos con estado, resumen)``: cada paso queda ``hecho``, ``actual`` o ``pendiente`` segun las series que ya
    se completaron hoy; el ``actual`` es el primero que falta."""
    hechas = {}
    for r in registros_de_hoy:
        if r.get("modo") in ("autoguiado", "supervisado") and r.get("fk_id_item_capsula") is not None and serie_completa(r):
            hechas.setdefault(r["fk_id_item_capsula"], set()).add(r.get("serie"))
    salida, actual = [], None
    for p in pasos:
        n = len(hechas.get(p["id_item"], ()))
        if n >= p["series"]:
            estado = "hecho"
        elif actual is None:
            estado, actual = "actual", p["indice"]
        else:
            estado = "pendiente"
        salida.append({**p, "estado": estado, "series_hechas": min(n, p["series"])})
    completados = sum(1 for p in salida if p["estado"] == "hecho")
    return salida, {"total": len(salida), "completados": completados, "actual": actual,
                    "actual_numero": None if actual is None else actual + 1, "terminada": bool(salida) and actual is None}


def para_el_cliente(pasos, resumen, url_video, permite_saltar=False):
    """Plan que recibe el navegador (JSON): solo lo que necesita para conducir el recorrido."""
    campos = ("indice", "nombre", "tipo", "series", "lados", "cantidad", "unidad", "objetivo_camara", "descanso_seg",
              "instrucciones", "dosis_texto", "apoyo_texto", "tobillera_kg", "usa_tobillera", "nivel", "estado", "id_item", "tipo_evaluacion")
    return {
        "pasos": [{**{c: p[c] for c in campos}, "video": url_video(p["video"]) if p["video"] else None} for p in pasos],
        "extension_descanso_seg": EXTENSION_DESCANSO_SEG, "max_extensiones": MAX_EXTENSIONES,
        "paso_inicial": resumen["actual"] if resumen["actual"] is not None else 0,
        "permite_saltar": permite_saltar,
    }
