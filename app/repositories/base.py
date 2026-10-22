"""Piezas comunes de la capa de acceso a datos: cliente inyectable y normalizacion de respuestas."""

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
    """Acceso a datos con cliente de Supabase inyectable."""

    def __init__(self, cliente=None):
        self._cliente = cliente

    @property
    def cliente(self):
        if self._cliente is None:
            from app import supabase
            self._cliente = supabase
        return self._cliente

    def _tabla(self, nombre):
        return self.cliente.table(nombre)
