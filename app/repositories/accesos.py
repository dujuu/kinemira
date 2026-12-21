"""Acceso a datos de la cuenta y del codigo de acceso de la persona mayor (rol «Paciente»)."""

from datetime import datetime, timezone

from app.repositories.base import _filas, _primera

_ROL_PACIENTE = "Paciente"


class AccesosMixin:
    """La cuenta de la persona mayor y sus codigos de acceso (de cada uno solo se guarda la huella)."""

    def get_usuario_de_paciente(self, id_paciente):
        return _primera(self.como_servicio()._tabla("Usuarios").select("*").eq("fk_id_paciente", id_paciente).limit(1).execute())

    def crear_usuario_de_paciente(self, id_paciente, username, password_hash, nombre_completo):
        """Cuenta con rol Paciente vinculada a la ficha. La contrasena es un valor que nadie conoce."""
        fila = {"username": username, "password": password_hash, "rol": _ROL_PACIENTE,
                "nombre_completo": nombre_completo, "fk_id_paciente": id_paciente}
        return _primera(self.como_servicio()._tabla("Usuarios").insert(fila).execute())

    def get_acceso_por_huella(self, huella):
        return _primera(self._tabla("AccesosPaciente").select("*").eq("huella", huella).limit(1).execute())

    def get_acceso(self, id_acceso):
        try:
            id_acceso = int(id_acceso)
        except (TypeError, ValueError):
            return None
        return _primera(self._tabla("AccesosPaciente").select("*").eq("id", id_acceso).limit(1).execute())

    def get_acceso_activo_de(self, id_paciente):
        """El codigo vigente (sin revocar) del paciente, aunque haya caducado; None si no tiene."""
        return _primera(self._tabla("AccesosPaciente").select("*").eq("fk_id_paciente", id_paciente)
                        .is_("revocado_en", "null").limit(1).execute())

    def ultimo_acceso_de(self, id_paciente):
        """El codigo mas reciente (activo o no): para decir si nunca tuvo, caduco o se revoco."""
        filas = _filas(self._tabla("AccesosPaciente").select("*").eq("fk_id_paciente", id_paciente).execute())
        return max(filas, key=lambda a: (str(a.get("creado_en") or ""), a.get("id") or 0), default=None)

    def revocar_accesos_de(self, id_paciente):
        ahora = datetime.now(timezone.utc).isoformat()
        self._tabla("AccesosPaciente").update({"revocado_en": ahora}).eq("fk_id_paciente", id_paciente) \
            .is_("revocado_en", "null").execute()

    def crear_acceso(self, id_paciente, huella, expira_en, creado_por):
        return _primera(self._tabla("AccesosPaciente").insert({
            "fk_id_paciente": id_paciente, "huella": huella, "expira_en": expira_en.isoformat(),
            "creado_por": creado_por}).execute())

    def registrar_uso_de_acceso(self, id_acceso):
        ahora = datetime.now(timezone.utc).isoformat()
        self._tabla("AccesosPaciente").update({"ultimo_uso": ahora}).eq("id", id_acceso).execute()
