"""Guardado del resultado de una sesión de cámara en ``Registros`` (sin Flask)."""

from datetime import datetime, timezone

MOTIVOS = ("finalizada", "desconexion")


def construir_registro(contexto, resumen, motivo, finalizado_en=None):
    """Fila de ``Registros`` a partir del contexto verificado (token) y el resumen."""
    if motivo not in MOTIVOS:
        raise ValueError(f"Motivo de fin no válido: {motivo}")
    return {
        "fk_id_paciente": contexto["paciente"],
        "fk_id_rutina": contexto.get("rutina"),
        # Si viene de una capsula (autoguiado o supervisado) se guarda de cual, y como se midio.
        "fk_id_capsula": contexto.get("capsula"), "fk_id_item_capsula": contexto.get("item_capsula"),
        "fk_id_asignacion": contexto.get("asignacion"), "serie": contexto.get("serie"),
        "modo": contexto.get("modo") or "rutina", "medicion": contexto.get("medicion") or "camara",
        "repeticiones_objetivo": contexto.get("objetivo"),
        "fk_id_ejercicio": contexto["ejercicio"],
        "sesion_camara": contexto["sesion_camara"],
        "iniciado_en": resumen.inicio.isoformat(),
        "finalizado_en": (finalizado_en or datetime.now(timezone.utc)).isoformat(),
        "motivo_fin": motivo,
        "repeticiones": resumen.repeticiones,
        "duracion": resumen.duracion_segundos,
        "repeticiones_incompletas": resumen.repeticiones_incompletas,
        "movimientos_bruscos": resumen.movimientos_bruscos,
        "alertas_asimetria": resumen.alertas_asimetria,
        "rango_medio": resumen.rango_medio,
        "asimetria_maxima": resumen.asimetria_maxima,
        "detalle": {"tipo": resumen.tipo, "cuadros": resumen.cuadros,
                    "cuadros_con_persona": resumen.cuadros_con_persona,
                    "errores_forma": resumen.errores_forma},
    }


def guardar(repo, contexto, resumen, motivo, finalizado_en=None):
    """Inserta el registro de la sesión; devuelve ``(fila, creado)``.

    Idempotente: el mismo ``sesion_camara`` nunca produce dos filas (``creado`` False
    la segunda vez), y no se guarda una sesión sin actividad."""
    if not resumen.tiene_actividad:
        return None, False
    return repo.guardar_registro_de_camara(construir_registro(contexto, resumen, motivo, finalizado_en))


def construir_registro_sin_camara(contexto, valor, inicio, fin):
    """Fila de ``Registros`` de una serie que no cuenta el motor: ``medicion`` 'tiempo' (cuenta regresiva completa) o
    'declarada' (la persona dijo que termino). Lo declarado guarda las repeticiones que se pedian; lo de tiempo, los
    segundos mantenidos. Solo se guarda cuando la serie se completo."""
    medicion = contexto["medicion"]
    if medicion not in ("tiempo", "declarada"):
        raise ValueError(f"Medicion no valida para una serie sin camara: {medicion}")
    objetivo = contexto.get("objetivo")
    return {
        "fk_id_paciente": contexto["paciente"], "fk_id_ejercicio": contexto["ejercicio"],
        "fk_id_capsula": contexto.get("capsula"), "fk_id_item_capsula": contexto.get("item_capsula"),
        "fk_id_asignacion": contexto.get("asignacion"), "serie": contexto.get("serie"),
        "sesion_camara": contexto["sesion"], "iniciado_en": inicio.isoformat(), "finalizado_en": fin.isoformat(),
        "motivo_fin": "finalizada", "modo": contexto.get("modo") or "autoguiado", "medicion": medicion,
        "repeticiones": objetivo if medicion == "declarada" else None,
        "duracion": valor if medicion == "tiempo" else None,
        "repeticiones_objetivo": objetivo if medicion == "declarada" else None,
        "detalle": {"tipo": contexto.get("tipo"), "lado": contexto.get("lado")},
    }
