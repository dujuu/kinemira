"""Acceso a datos de los ejercicios no aptos para cada limitacion (HU-11)."""

from app.repositories.base import _filas


class IncompatibilidadesMixin:
    """La definen los administradores con lo que dicte el cliente; los kinesiologos solo la consultan."""

    def listar_incompatibilidades_de_limitacion(self, id_limitacion):
        if id_limitacion is None:
            return []
        return _filas(self._tabla("EjercicioIncompatibilidades").select("*").eq("fk_id_limitacion", id_limitacion).execute())

    def listar_incompatibilidades_de_ejercicio(self, id_ejercicio):
        return _filas(self._tabla("EjercicioIncompatibilidades").select("*").eq("fk_id_ejercicio", id_ejercicio).execute())

    def definir_incompatibilidades(self, id_ejercicio, items, id_usuario):
        """Reemplaza, atomicamente, todo lo que este ejercicio tenia marcado. ``items``: ``[{fk_id_limitacion, motivo}]``."""
        self.cliente.rpc("definir_incompatibilidades", {"p_ejercicio": id_ejercicio, "p_items": items,
                                                        "p_usuario": id_usuario}).execute()
