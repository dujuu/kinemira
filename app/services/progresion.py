"""Sugerencias de progresion de los ejercicios de fuerza. Sin Flask ni base de datos.

La regla sale del protocolo del cliente (SENAMA, *Estandares de Calidad para ELEAM*, 2016, protocolo 15 «Actividad Fisica y
Gerontopsicomotricidad», pag. 209-210): el esfuerzo se ajusta segun cuantas repeticiones logra la persona con el peso que usa.
«Si la persona mayor no puede levantar o empujar un peso 8 veces seguidas, quiere decir que es demasiado peso y se debe
reducir. Si puede levantar el peso 15 veces de una vez, quiere decir que es muy liviano y se debe aumentar.»

El sistema SOLO SUGIERE: el que decide es el kinesiologo (advierte, nunca bloquea; ver CONTEXTO_KINEMIRA, regla 8). Por eso cada
sugerencia dice en que datos se basa. Los numeros del protocolo (8 y 15) son los del documento; todo lo demas es una
heuristica propia y esta marcada ``PENDIENTE_VALIDAR`` por el kinesiologo del cliente, igual que el umbral de adherencia.

Alcance, a proposito acotado:

* Solo ejercicios de ``fortalecimiento`` (la regla del protocolo habla de levantar y empujar peso); equilibrio, flexibilidad y
  caminata no se «suben» por repeticiones.
* Solo lo medido con camara y contado en repeticiones; no se mezclan segundos, pasos ni lo declarado.
* La camara cuenta ambas piernas (o brazos) juntas: en un ejercicio «por cada lado» se compara la MITAD, que es lo que hizo con cada
  uno. Si la serie no trae un objetivo (evaluacion suelta) no se sabe cuantos lados hizo, y no se sugiere nada.
* Una serie cortada por desconexion no es un resultado y no se cuenta.
* Hacen falta ``SESIONES`` dias seguidos cumpliendo la condicion: un buen dia no cambia un plan."""

from app.services import evolucion
from app.services.adherencia import dia_de

REPS_SUBIR = 15          # protocolo SENAMA: con 15 repeticiones el peso es muy liviano
REPS_BAJAR = 8           # protocolo SENAMA: sin llegar a 8 el peso es demasiado
SESIONES = 2             # PENDIENTE_VALIDAR por el kinesiologo: cuantos dias seguidos deben cumplir la condicion
CALIDAD_MINIMA = 0.7     # PENDIENTE_VALIDAR: bajo esta proporcion de repeticiones sin alertas, no se sugiere subir
ORDEN = {"bajar": 0, "tecnica": 1, "subir": 2}

NOTA = ("Es una sugerencia a partir de los resultados guardados, no una indicación: decide el kinesiólogo. "
        "Los números salen del protocolo de SENAMA (2016); cuántas sesiones seguidas se piden y la calidad mínima son valores "
        "provisionales que el cliente debe confirmar.")


def _dia(registro):
    return dia_de(registro.get("finalizado_en") or registro.get("iniciado_en"))


def _lados(registro):
    return 2 if (registro.get("Ejercicios") or {}).get("por_lado") else 1


def _elegible(registro):
    ejercicio = registro.get("Ejercicios") or {}
    if ejercicio.get("por_lado") and not registro.get("repeticiones_objetivo"):
        return False
    return ((registro.get("medicion") or "camara") == "camara" and ejercicio.get("tipo") == "fortalecimiento"
            and (ejercicio.get("unidad_dosis") or "repeticiones") == "repeticiones" and registro.get("motivo_fin") != "desconexion")


def _por_dia(registros):
    """``{id_ejercicio: {"nombre", "dias": {dia: {repeticiones, series, alertas, objetivo}}}}`` de las series elegibles."""
    ejercicios = {}
    for r in registros:
        dia = _dia(r)
        if dia is None or not _elegible(r):
            continue
        e = ejercicios.setdefault(r["fk_id_ejercicio"], {"nombre": (r.get("Ejercicios") or {}).get("nombre") or "Ejercicio eliminado",
                                                         "lados": _lados(r),
                                                         "dias": {}})
        d = e["dias"].setdefault(dia, {"repeticiones": 0, "series": 0, "alertas": 0, "objetivo": None})
        d["repeticiones"] += r.get("repeticiones") or 0
        d["series"] += 1
        d["alertas"] += evolucion.episodios_de_alerta(r)
        if r.get("repeticiones_objetivo"):
            d["objetivo"] = max(d["objetivo"] or 0, r["repeticiones_objetivo"])
    return ejercicios


def _redondeo(valor):
    return round(valor, 1)


def _coma(valor):
    """Un numero como se escribe en Chile: coma decimal y sin «.0» de sobra (16,5 / 16)."""
    return f"{valor:g}".replace(".", ",")


def sugerencias(registros):
    """Lista de sugerencias, una por ejercicio de fuerza que lo amerita: ``subir``, ``bajar`` o ``tecnica`` (llega a las
    repeticiones, pero con demasiadas alertas: antes de subir la exigencia se revisa como lo hace). Vacia si no hay nada que decir."""
    salida = []
    for id_ejercicio, e in _por_dia(registros).items():
        if len(e["dias"]) < SESIONES:
            continue
        ultimos = [e["dias"][dia] for dia in sorted(e["dias"])[-SESIONES:]]
        promedios = [d["repeticiones"] / d["series"] / e["lados"] for d in ultimos]       # por serie y por lado
        calidades = [evolucion.calidad_de(d["repeticiones"], d["alertas"]) for d in ultimos]
        objetivos = [d["objetivo"] and d["objetivo"] / e["lados"] for d in ultimos]
        por_serie = "repeticiones por serie" + (" de cada lado" if e["lados"] == 2 else "")
        # Si la capsula pedia menos que el umbral, lo pedido manda: quien hace lo que se le pidio no esta «flojo» ni «pasado».
        llega = all(p >= REPS_SUBIR and (o is None or p >= o) for p, o in zip(promedios, objetivos))
        no_llega = all(p < REPS_BAJAR and (o is None or p < o) for p, o in zip(promedios, objetivos))
        promedio = _redondeo(sum(promedios) / len(promedios))
        base = {"id_ejercicio": id_ejercicio, "nombre": e["nombre"], "promedio": promedio, "sesiones": SESIONES,
                "ultima": max(e["dias"])}
        if llega and all(c is None or c >= CALIDAD_MINIMA for c in calidades):
            salida.append({**base, "accion": "subir", "titulo": "Subir la exigencia",
                           "texto": f"En sus últimas {SESIONES} sesiones hizo {_coma(promedio)} {por_serie}; desde las {REPS_SUBIR} "
                                    "el protocolo considera el peso muy liviano. Puede ser más carga o un nivel más difícil."})
        elif llega:
            salida.append({**base, "accion": "tecnica", "titulo": "Revisar la técnica antes de subir",
                           "texto": f"Llega a {_coma(promedio)} {por_serie}, pero con muchas alertas de movimiento: conviene "
                                    "revisar cómo lo hace antes de pedirle más."})
        elif no_llega:
            salida.append({**base, "accion": "bajar", "titulo": "Bajar la exigencia",
                           "texto": f"En sus últimas {SESIONES} sesiones hizo {_coma(promedio)} {por_serie}, menos de {REPS_BAJAR}; "
                                    "el protocolo considera el peso demasiado. Puede ser menos carga o un nivel más fácil."})
    salida.sort(key=lambda s: (ORDEN[s["accion"]], s["nombre"]))
    return salida
