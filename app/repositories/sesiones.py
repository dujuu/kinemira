"""Acceso a datos de las sesiones registradas por el kinesiologo."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_SESION = ("fk_id_paciente", "fecha", "objetivo", "evaluacion", "comentarios", "creado_por")


class SesionesMixin:
    """Acceso a datos de las sesiones registradas por el kinesiologo"""

    def get_sesion(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Sesiones").select("*").eq("id", id).limit(1).execute())

    def listar_sesiones_de(self, id_paciente):
        return _filas(
            self._tabla("Sesiones").select("*").eq("fk_id_paciente", id_paciente).order("id").execute()
        )

    def crear_sesion(self, datos):
        return _primera(self._tabla("Sesiones").insert(_solo_permitidos(datos, CAMPOS_SESION)).execute())

    def actualizar_sesion(self, id, datos):
        cambios = _solo_permitidos(datos, CAMPOS_SESION)
        return _primera(self._tabla("Sesiones").update(cambios).eq("id", id).execute())

    def eliminar_sesion(self, id):
        self._tabla("Sesiones").delete().eq("id", id).execute()

    def get_paciente_id_de_sesion(self, id_sesion):
        sesion = self.get_sesion(id_sesion)
        return sesion.get("fk_id_paciente") if sesion else None
