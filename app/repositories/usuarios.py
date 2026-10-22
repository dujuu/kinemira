"""Acceso a datos de usuarios."""

from datetime import datetime, timezone

from app.repositories.base import _filas, _limpiar_busqueda, _primera, _solo_permitidos

CAMPOS_USUARIO_EDITABLES = ("nombre_completo", "rol", "activo", "debe_cambiar_password")


class UsuariosMixin:
    """Acceso a datos de usuarios"""

    def get_usuario(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Usuarios").select("*").eq("id", id).limit(1).execute())

    def get_usuario_por_username(self, username):
        if not username:
            return None
        return _primera(
            self._tabla("Usuarios").select("*").eq("username", username).limit(1).execute()
        )

    def listar_todos_los_usuarios(self):
        """Todas las cuentas con su valor de contrasena; solo para el comando de mantenimiento de HU-29."""
        return _filas(self._tabla("Usuarios").select("id,username,password").order("id").execute())

    def listar_usuarios(self, q=None, rol=None, estado=None):
        """Filtra por texto (username/nombre), rol y estado ('activo'/'inactivo')."""
        # Las cuentas de las personas mayores (rol Paciente) se gestionan desde la ficha de cada una, no aqui.
        consulta = self._tabla("Usuarios").select("*").neq("rol", "Paciente")
        termino = _limpiar_busqueda(q) if q else ""
        if termino:
            consulta = consulta.or_(
                f"username.ilike.%{termino}%,nombre_completo.ilike.%{termino}%"
            )
        if rol:
            consulta = consulta.eq("rol", rol)
        if estado in ("activo", "inactivo"):
            consulta = consulta.eq("activo", estado == "activo")
        return _filas(consulta.order("nombre_completo").order("id").execute())

    def crear_usuario(self, username, password_hash, rol, nombre_completo, debe_cambiar_password=False):
        fila = {
            "username": username,
            "password": password_hash,
            "rol": rol,
            "nombre_completo": nombre_completo,
        }
        if debe_cambiar_password:
            fila["debe_cambiar_password"] = True
        return _primera(self._tabla("Usuarios").insert(fila).execute())

    def actualizar_usuario(self, id, **campos):
        """Actualiza solo campos de la lista blanca (el username no es editable)."""
        cambios = _solo_permitidos(campos, CAMPOS_USUARIO_EDITABLES)
        if not cambios:
            return self.get_usuario(id)
        return _primera(self._tabla("Usuarios").update(cambios).eq("id", id).execute())

    def actualizar_password(self, id, password_hash, debe_cambiar=False):
        cambios = {"password": password_hash, "debe_cambiar_password": bool(debe_cambiar)}
        return _primera(self._tabla("Usuarios").update(cambios).eq("id", id).execute())

    def registrar_acceso(self, id):
        ahora = datetime.now(timezone.utc).isoformat()
        return _primera(
            self._tabla("Usuarios").update({"ultimo_acceso": ahora}).eq("id", id).execute()
        )

    def set_activo(self, id, activo):
        return _primera(
            self._tabla("Usuarios").update({"activo": bool(activo)}).eq("id", id).execute()
        )

    def contar_admins_activos(self):
        respuesta = (
            self._tabla("Usuarios").select("id")
            .eq("rol", "Administrador").eq("activo", True).execute()
        )
        return len(_filas(respuesta))

    def username_existe(self, username):
        return self.get_usuario_por_username(username) is not None
