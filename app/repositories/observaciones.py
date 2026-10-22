"""Acceso a datos de las observaciones del kinesiologo sobre un paciente (HU-25)."""

from app.repositories.base import _filas, _primera


class ObservacionesMixin:
    """Notas fechadas: se agregan y se leen, no se editan ni se borran (son parte del seguimiento clinico)."""

    def listar_observaciones_de(self, id_paciente, limite=50):
        """Las mas recientes primero."""
        return _filas(self._tabla("Observaciones").select("*").eq("fk_id_paciente", id_paciente)
                      .order("fecha", desc=True).order("id", desc=True).limit(limite).execute())

    def crear_observacion(self, id_paciente, id_usuario, texto, fecha):
        return _primera(self._tabla("Observaciones").insert({
            "fk_id_paciente": id_paciente, "fk_id_usuario": id_usuario, "texto": texto, "fecha": fecha.isoformat()}).execute())
