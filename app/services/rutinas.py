"""Orden de los ejercicios dentro de una rutina (sin Flask ni base de datos).

El orden se guarda como enteros espaciados (10, 20, 30...) para poder mover un
ejercicio entre otros dos sin reescribir toda la lista; solo cuando no queda hueco
entre vecinos se renumera la rutina completa.
"""

PASO = 10


def _ordenados(items):
    return sorted(items, key=lambda i: (i.get("orden") or 0, i.get("id") or 0))


def plan_mover(items, id_item, direccion):
    """Que hacer para mover ``id_item`` una posicion hacia ``direccion`` ('arriba'|'abajo').

    Devuelve ``("fijar", id_item, nuevo_orden)``, ``("renumerar", [ids en el orden final])``
    o ``None`` si ya esta en el extremo (o no existe).
    """
    items = _ordenados(items)
    ids = [i["id"] for i in items]
    if id_item not in ids or direccion not in ("arriba", "abajo"):
        return None
    pos = ids.index(id_item)
    if direccion == "arriba":
        if pos == 0:
            return None
        vecino = items[pos - 1]
        limite = items[pos - 2]["orden"] if pos >= 2 else 0
        nuevo = (limite + vecino["orden"]) // 2
        hay_hueco = limite < nuevo < vecino["orden"]
        final = ids[:pos - 1] + [id_item, ids[pos - 1]] + ids[pos + 1:]
    else:
        if pos == len(items) - 1:
            return None
        vecino = items[pos + 1]
        limite = items[pos + 2]["orden"] if pos + 2 < len(items) else vecino["orden"] + PASO
        nuevo = (vecino["orden"] + limite) // 2
        hay_hueco = vecino["orden"] < nuevo < limite
        final = ids[:pos] + [ids[pos + 1], id_item] + ids[pos + 2:]
    return ("fijar", id_item, nuevo) if hay_hueco else ("renumerar", final)


def orden_siguiente(items):
    """Orden para un ejercicio agregado al final."""
    return max((i.get("orden") or 0 for i in items), default=0) + PASO
