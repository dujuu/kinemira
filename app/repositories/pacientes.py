"""Acceso a datos de pacientes y del catalogo de limitaciones."""

from datetime import datetime, timezone

from app.repositories.base import _filas, _limpiar_busqueda, _primera, _solo_permitidos

CAMPOS_PACIENTE = (
    "fk_id_kinesiologo", "fk_id_limitacion", "fecha_nacimiento",
    "nombre_completo", "genero", "peso", "estatura", "creado_por", "vision", "audicion", "autoriza_video", "autoriza_video_en",
)


class PacientesMixin:
    """Acceso a datos de pacientes y del catalogo de limitaciones"""

    def get_paciente(self, id_paciente):
        if id_paciente is None:
            return None
        return _primera(
            self._tabla("Pacientes").select("*").eq("id_paciente", id_paciente).limit(1).execute()
        )

    def listar_pacientes_de(self, id_kinesiologo, q=None):
        consulta = (self._tabla("Pacientes").select("*").eq("fk_id_kinesiologo", id_kinesiologo)
                    .eq("activo", True))
        termino = _limpiar_busqueda(q) if q else ""
        if termino:
            consulta = consulta.ilike("nombre_completo", f"%{termino}%")
        return _filas(consulta.order("id_paciente").execute())

    def crear_paciente(self, datos):
        fila = _solo_permitidos(datos, CAMPOS_PACIENTE)
        return _primera(self._tabla("Pacientes").insert(fila).execute())

    def actualizar_paciente(self, id, datos):
        cambios = _solo_permitidos(datos, CAMPOS_PACIENTE)
        if not cambios:
            return self.get_paciente(id)
        return _primera(self._tabla("Pacientes").update(cambios).eq("id_paciente", id).execute())

    def set_guia_por_voz(self, id_paciente, activa):
        """HU-22: la voz se activa o desactiva por paciente."""
        return _primera(self._tabla("Pacientes").update({"guia_por_voz": bool(activa)}).eq("id_paciente", id_paciente).execute())

    def inactivar_paciente(self, id, id_usuario):
        """Borrado logico: la ficha deja de listarse pero su historial clinico se conserva."""
        cambios = {"activo": False, "inactivado_en": datetime.now(timezone.utc).isoformat(),
                   "inactivado_por": id_usuario}
        return _primera(self._tabla("Pacientes").update(cambios).eq("id_paciente", id).execute())


    def listar_limitaciones(self):
        """Catalogo de limitaciones fisicas vigentes (se amplia con filas, sin tocar el esquema)."""
        return _filas(self._tabla("Limitaciones").select("*").eq("activa", True).order("id").execute())
