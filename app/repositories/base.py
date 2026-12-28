"""Piezas comunes de la capa de acceso a datos: cliente inyectable y normalizacion de respuestas."""

from datetime import datetime, timezone

_CARACTERES_FILTRO = ",()%*\\\"'"


def _filas(respuesta):
    """Normaliza la respuesta de supabase-py a una lista de dicts."""
    datos = getattr(respuesta, "data", None)
    if datos is None and isinstance(respuesta, (tuple, list)) and len(respuesta) > 1:
        datos = respuesta[1]
    if datos is None:
        return []
    if isinstance(datos, dict):
        return [datos]
    return list(datos)


def _primera(respuesta):
    filas = _filas(respuesta)
    return filas[0] if filas else None


def _limpiar_busqueda(texto):
    return "".join(c for c in str(texto) if c not in _CARACTERES_FILTRO).strip()


def _solo_permitidos(datos, permitidos):
    return {k: v for k, v in (datos or {}).items() if k in permitidos}


class RepositorioBase:
    """Acceso a datos con cliente de Supabase inyectable.

    Sin cliente inyectado (produccion) cada peticion consulta con la identidad de quien la hace y la base aplica sus
    politicas de fila (HU-30; ver repositories/identidad.py). ``como_servicio()`` devuelve el repositorio con la clave de
    servicio, que las omite: se usa a proposito y solo donde se documenta en docs/seguridad_controles.md.
    """

    def __init__(self, cliente=None):
        self._cliente = cliente

    @property
    def cliente(self):
        if self._cliente is not None:
            return self._cliente
        from app.repositories.identidad import cliente_de_la_peticion
        return cliente_de_la_peticion()

    def como_servicio(self):
        """Repositorio con la clave de servicio. Con un cliente inyectado (pruebas) es el mismo repositorio."""
        if self._cliente is not None:
            return self
        from app import supabase
        return type(self)(supabase)

    def _tabla(self, nombre):
        return self.cliente.table(nombre)


def anular(tabla, id_fila, id_paciente, id_usuario, motivo):
    """Marca como anulada una fila (observacion o registro) de ESE paciente; None si no existe o ya lo estaba. Los filtros van en la misma
    escritura, asi dos clics a la vez anulan una sola vez y no se puede pisar el motivo original."""
    cambios = {"anulada_en": datetime.now(timezone.utc).isoformat(), "anulada_por": id_usuario, "motivo_anulacion": motivo}
    return _primera(tabla.update(cambios).eq("id", id_fila).eq("fk_id_paciente", id_paciente).is_("anulada_en", "null").execute())
