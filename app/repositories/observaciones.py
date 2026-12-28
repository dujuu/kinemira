"""Acceso a datos de las observaciones del kinesiologo sobre un paciente (HU-25)."""

from app.repositories.base import _filas, _primera, anular


class ObservacionesMixin:
    """Notas fechadas: se agregan y se leen, no se editan ni se borran (son parte del seguimiento clinico). Si una quedo en
    la ficha equivocada se ANULA con un motivo: sigue a la vista, tachada."""

    def listar_observaciones_de(self, id_paciente, limite=50, con_anuladas=True):
        """Las mas recientes primero. ``con_anuladas=False`` para lo que se entrega (reportes): una anulada puede hablar de otra persona."""
        consulta = self._tabla("Observaciones").select("*").eq("fk_id_paciente", id_paciente)
        if not con_anuladas:
            consulta = consulta.is_("anulada_en", "null")
        return _filas(consulta.order("fecha", desc=True).order("id", desc=True).limit(limite).execute())

    def crear_observacion(self, id_paciente, id_usuario, texto, fecha):
        return _primera(self._tabla("Observaciones").insert({
            "fk_id_paciente": id_paciente, "fk_id_usuario": id_usuario, "texto": texto, "fecha": fecha.isoformat()}).execute())

    def anular_observacion(self, id_observacion, id_paciente, id_usuario, motivo):
        """La fila anulada, o None si no es de ese paciente o ya estaba anulada."""
        return anular(self._tabla("Observaciones"), id_observacion, id_paciente, id_usuario, motivo)
