"""Acceso a datos de la auditoria de accesos (solo agregar y consultar)."""

from app.repositories.base import _filas, _solo_permitidos

CAMPOS_AUDITORIA = (
    "usuario_id", "username", "rol", "accion", "metodo", "ruta", "paciente_id",
    "estado_http", "resultado", "ip", "agente",
)


class AuditoriaMixin:
    """Acceso a datos de la auditoria de accesos (solo agregar y consultar)"""

    def registrar_auditoria(self, evento):
        """Agrega un registro (la tabla es de solo agregar; ver su migracion)."""
        fila = _solo_permitidos(evento, CAMPOS_AUDITORIA)
        self._tabla("Auditoria").insert(fila, returning="minimal").execute()

    def listar_auditoria(self, usuario_id=None, paciente_id=None, resultado=None,
                         desde=None, hasta_exclusivo=None, offset=0, limite=25):
        """Eventos del mas reciente al mas antiguo; devuelve ``(filas, total)``.

        ``desde`` y ``hasta_exclusivo`` son datetimes con zona (o ISO-8601)."""
        consulta = self._tabla("Auditoria").select("*", count="exact")
        for campo, valor in (("usuario_id", usuario_id), ("paciente_id", paciente_id),
                             ("resultado", resultado)):
            if valor not in (None, ""):
                consulta = consulta.eq(campo, valor)
        if desde is not None:
            consulta = consulta.gte("ocurrido_en", getattr(desde, "isoformat", lambda: desde)())
        if hasta_exclusivo is not None:
            consulta = consulta.lt("ocurrido_en", getattr(hasta_exclusivo, "isoformat", lambda: hasta_exclusivo)())
        respuesta = (consulta.order("ocurrido_en", desc=True).order("id", desc=True)
                     .range(offset, offset + limite - 1).execute())
        return _filas(respuesta), getattr(respuesta, "count", None) or 0
