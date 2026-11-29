"""Acceso a datos de las grabaciones de video de los ejercicios (la fila; el archivo vive en el almacén privado)."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_GRABACION = (
    "fk_id_paciente", "fk_id_usuario", "fk_id_ejercicio", "sesion_camara", "ruta", "mime", "bytes", "duracion",
    "creado_en", "eliminar_en",
)


def _iso(instante):
    return instante.isoformat() if hasattr(instante, "isoformat") else str(instante)


class GrabacionesMixin:
    """Acceso a datos de las grabaciones de video de los ejercicios.

    Las lecturas para mostrar (``get_grabacion``, ``get_grabacion_de_sesion``, ``listar_grabaciones_de``) van con la identidad
    de quien pregunta: la política de fila de ``Grabaciones`` solo deja ver las de los pacientes del propio kinesiólogo (ni el
    administrador ni la persona mayor las ven). Escribir, borrar y barrer lo vencido son cosas del sistema: ninguna identidad
    de usuario tiene permiso, así que van con la clave de servicio (``como_servicio()``) y solo después de que el servidor
    verificó un ticket firmado o por la purga.
    """

    def get_grabacion(self, id_grabacion):
        if id_grabacion is None:
            return None
        return _primera(self._tabla("Grabaciones").select("*").eq("id", id_grabacion).limit(1).execute())

    def get_grabacion_de_sesion(self, sesion_camara):
        return _primera(self._tabla("Grabaciones").select("*").eq("sesion_camara", sesion_camara).limit(1).execute())

    def guardar_grabacion(self, fila):
        """Inserta la grabación de una sesión de cámara; ``(fila, creado)``. Idempotente por ``sesion_camara``.

        La comprobación previa evita el error en el caso normal; el índice único de la base es la garantía real cuando dos
        subidas de la misma sesión llegan a la vez (gana la primera y la otra recibe la fila ya guardada)."""
        servicio = self.como_servicio()
        existente = servicio.get_grabacion_de_sesion(fila["sesion_camara"])
        if existente:
            return existente, False
        try:
            nueva = _primera(servicio._tabla("Grabaciones").insert(_solo_permitidos(fila, CAMPOS_GRABACION)).execute())
        except Exception as error:
            if "23505" in str(error) or "duplicate key" in str(error).lower():
                return servicio.get_grabacion_de_sesion(fila["sesion_camara"]), False
            raise
        return nueva, True

    def listar_grabaciones_de(self, id_paciente, ahora):
        """Las grabaciones NO vencidas del paciente, de la más nueva a la más vieja.

        Lo vencido no se devuelve aunque la purga no haya corrido: un video pasa a no existir en el instante en que vence."""
        return _filas(self._tabla("Grabaciones").select("*").eq("fk_id_paciente", id_paciente)
                      .gt("eliminar_en", _iso(ahora)).order("creado_en", desc=True).order("id", desc=True).execute())

    def listar_grabaciones_de_sesiones(self, id_paciente, sesiones, ahora):
        """Las grabaciones NO vencidas de esas sesiones de cámara del paciente (para marcar en el historial cuáles tienen video).

        Una sola consulta para toda la página: ``id``, ``sesion_camara`` y ``eliminar_en``. Las sesiones se comparan como texto
        (``Registros.sesion_camara`` es ``uuid`` y aquí es ``text``)."""
        sesiones = sorted({str(s) for s in sesiones if s})
        if not sesiones:
            return []
        return _filas(self._tabla("Grabaciones").select("id, fk_id_paciente, sesion_camara, eliminar_en").eq("fk_id_paciente", id_paciente)
                      .in_("sesion_camara", sesiones).gt("eliminar_en", _iso(ahora)).execute())

    def listar_grabaciones_vencidas(self, ahora, limite, excluir=()):
        """Hasta ``limite`` grabaciones que ya vencieron (``eliminar_en <= ahora``), las más viejas primero (la purga).

        ``excluir``: ids que no se piden (los que esta pasada ya intentó y fallaron: así no bloquean a las demás)."""
        consulta = self.como_servicio()._tabla("Grabaciones").select("*").lte("eliminar_en", _iso(ahora))
        if excluir:
            consulta = consulta.not_.in_("id", sorted(excluir))
        return _filas(consulta.order("eliminar_en").order("id").limit(limite).execute())

    def eliminar_grabacion(self, id_grabacion):
        """Borra la fila (el archivo se borra antes, en ``services/grabaciones.purgar``). Idempotente."""
        self.como_servicio()._tabla("Grabaciones").delete().eq("id", id_grabacion).execute()
