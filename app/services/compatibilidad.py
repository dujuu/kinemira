"""Ejercicios no aptos para la limitacion de un paciente (HU-11), sin Flask ni base de datos.

Las incompatibilidades las define el cliente (la tabla nace vacia, ver la migracion); aqui solo se cruzan con lo que el
kinesiologo agrega. La advertencia INFORMA y nunca bloquea: la decision clinica es del profesional."""


def advertencias(ids_ejercicio, incompatibilidades, catalogo):
    """Una advertencia por cada ejercicio de ``ids_ejercicio`` que figura como no apto en ``incompatibilidades``.

    ``incompatibilidades``: filas ya filtradas por la limitacion del paciente; ``catalogo``: ``{id: ejercicio}``.
    Devuelve ``[{id_ejercicio, nombre, motivo}]`` sin repetidos, en el orden en que llegaron."""
    por_ejercicio = {i["fk_id_ejercicio"]: i.get("motivo") for i in incompatibilidades}
    vistos, salida = set(), []
    for id_ejercicio in ids_ejercicio:
        if id_ejercicio in por_ejercicio and id_ejercicio not in vistos:
            vistos.add(id_ejercicio)
            nombre = (catalogo.get(id_ejercicio) or {}).get("nombre") or "Ejercicio"
            salida.append({"id_ejercicio": id_ejercicio, "nombre": nombre, "motivo": por_ejercicio[id_ejercicio]})
    return salida


def mensaje(advertencias_, limitacion):
    """Frase para el kinesiologo; vacia si no hay nada que advertir. Siempre deja claro que se guardo y que decide el."""
    if not advertencias_:
        return ""
    partes = [f"«{a['nombre']}»" + (f" ({a['motivo']})" if a["motivo"] else "") for a in advertencias_]
    unico = len(advertencias_) == 1
    return (f"Atención: {', '.join(partes)} {'figura' if unico else 'figuran'} como {'no apto' if unico else 'no aptos'} para la "
            f"limitación «{limitacion}» de este paciente. {'Se guardó' if unico else 'Se guardaron'} igual: la decisión es tuya.")


def mensaje_sin_revisar(limitacion):
    return (f"Limitación «{limitacion}» sin contraindicaciones revisadas: todavía no se ha definido qué ejercicios no son aptos para ella, "
            "así que el sistema no puede advertirte. Revisa tú que los ejercicios sean adecuados para esta persona.")
