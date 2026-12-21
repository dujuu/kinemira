"""Acceso a datos de la asignacion de capsulas a pacientes (vigencia y frecuencia semanal)."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_ASIGNACION = ("fk_id_capsula", "fk_id_paciente", "fecha_inicio", "fecha_termino", "frecuencia_semanal",
                     "creado_por")


class AsignacionesMixin:
    """Un paciente no puede tener dos capsulas con fechas solapadas: lo garantiza la base."""

    def get_asignacion(self, id):
        if id is None:
            return None
        return _primera(self._tabla("AsignacionesCapsula").select("*").eq("id", id).limit(1).execute())

    def listar_asignaciones_de(self, id_paciente):
        """Asignaciones del paciente (la mas reciente primero), cada una con el nombre de su capsula."""
        respuesta = (self._tabla("AsignacionesCapsula").select("*, Capsulas(nombre, objetivo)")
                     .eq("fk_id_paciente", id_paciente).order("fecha_inicio", desc=True).order("id", desc=True).execute())
        return _filas(respuesta)

    def get_asignacion_vigente(self, id_paciente, hoy):
        """Asignacion cuyo rango incluye ``hoy`` (ISO ``YYYY-MM-DD``); como mucho una, por la restriccion."""
        respuesta = (self._tabla("AsignacionesCapsula").select("*, Capsulas(nombre, objetivo)")
                     .eq("fk_id_paciente", id_paciente).lte("fecha_inicio", hoy).gte("fecha_termino", hoy)
                     .limit(1).execute())
        return _primera(respuesta)

    def listar_asignaciones_vigentes_de(self, ids_pacientes, hoy):
        """``{id_paciente: asignacion}`` de las capsulas vigentes hoy (ISO ``YYYY-MM-DD``) de esos pacientes, en una consulta."""
        if not ids_pacientes:
            return {}
        respuesta = (self._tabla("AsignacionesCapsula").select("*").in_("fk_id_paciente", list(ids_pacientes))
                     .lte("fecha_inicio", hoy).gte("fecha_termino", hoy).execute())
        return {a["fk_id_paciente"]: a for a in _filas(respuesta)}

    def listar_asignaciones_de_capsula(self, id_capsula):
        """Todas las asignaciones (de cualquier paciente) que usan la capsula."""
        return _filas(self._tabla("AsignacionesCapsula").select("*").eq("fk_id_capsula", id_capsula).execute())

    def listar_asignaciones_activas_de_capsulas(self, ids_capsulas, hoy):
        """Asignaciones que aun no terminan (vigentes o futuras) de esas capsulas, ``hoy`` ISO ``YYYY-MM-DD``."""
        if not ids_capsulas:
            return []
        return _filas(self._tabla("AsignacionesCapsula").select("*").in_("fk_id_capsula", list(ids_capsulas))
                      .gte("fecha_termino", hoy).execute())

    def crear_asignacion(self, datos):
        return _primera(self._tabla("AsignacionesCapsula").insert(_solo_permitidos(datos, CAMPOS_ASIGNACION)).execute())

    def finalizar_asignacion(self, id, fecha_termino):
        """Acorta la vigencia (termina en ``fecha_termino``); la asignacion queda en el historial."""
        return _primera(self._tabla("AsignacionesCapsula").update({"fecha_termino": fecha_termino}).eq("id", id).execute())

    def ajustar_plan(self, id_asignacion, id_usuario, nombre, hoy):
        """HU-25, atomico: copia la capsula vigente, cierra la asignacion vieja hoy y asigna la copia desde manana.
        Devuelve ``{id_capsula, id_asignacion}``; el historial del plan anterior queda intacto."""
        respuesta = self.cliente.rpc("ajustar_plan", {"p_asignacion": id_asignacion, "p_usuario": id_usuario,
                                                      "p_nombre": nombre, "p_hoy": hoy.isoformat()}).execute()
        return _primera(respuesta)

    def eliminar_asignacion(self, id):
        self._tabla("AsignacionesCapsula").delete().eq("id", id).execute()
