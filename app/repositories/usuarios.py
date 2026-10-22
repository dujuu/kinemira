"""Acceso a datos de usuarios."""

from datetime import datetime, timezone

from app.repositories.base import _filas, _limpiar_busqueda, _primera, _solo_permitidos

CAMPOS_USUARIO_EDITABLES = ("nombre_completo", "rol", "activo", "debe_cambiar_password")
# Todo menos la contrasena: es lo unico que una identidad de usuario puede leer de la tabla (HU-30, ver la migracion rls_por_rol).
CAMPOS_USUARIO_PUBLICOS = ("id,username,rol,nombre_completo,activo,creado_en,ultimo_acceso,debe_cambiar_password,"
                           "modificado_en,fk_id_paciente")


class UsuariosMixin:
    """Acceso a datos de usuarios.

    La contrasena (su valor derivado) solo la ve y la escribe el servidor con la clave de servicio: los metodos que la tocan
    usan ``_cuentas()``; los que listan usan la identidad de la peticion y nunca la piden (HU-29 y HU-30).
    """

    def _cuentas(self):
        """La tabla de cuentas con la clave de servicio (altas, cambios y todo lo que toca la contrasena)."""
        return self.como_servicio()._tabla("Usuarios")

    def get_usuario(self, id):
        """La cuenta sin su contrasena. Antes de saber quien es (cargar la sesion) se pide con ``como_servicio()``."""
        if id is None:
            return None
        return _primera(self._tabla("Usuarios").select(CAMPOS_USUARIO_PUBLICOS).eq("id", id).limit(1).execute())

    def get_usuario_con_clave(self, id):
        """La cuenta completa, con el valor derivado de su contrasena (para verificarla al cambiarla)."""
        if id is None:
            return None
        return _primera(self._cuentas().select("*").eq("id", id).limit(1).execute())

    def get_usuario_por_username(self, username):
        if not username:
            return None
        return _primera(self._cuentas().select("*").eq("username", username).limit(1).execute())

    def listar_todos_los_usuarios(self):
        """Todas las cuentas con su valor de contrasena; solo para el comando de mantenimiento de HU-29."""
        return _filas(self._cuentas().select("id,username,password").order("id").execute())

    def listar_usuarios(self, q=None, rol=None, estado=None):
        """Filtra por texto (username/nombre), rol y estado ('activo'/'inactivo')."""
        # Las cuentas de las personas mayores (rol Paciente) se gestionan desde la ficha de cada una, no aqui.
        consulta = self._tabla("Usuarios").select(CAMPOS_USUARIO_PUBLICOS).neq("rol", "Paciente")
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
        return _primera(self._cuentas().insert(fila).execute())

    def actualizar_usuario(self, id, **campos):
        """Actualiza solo campos de la lista blanca (el username no es editable)."""
        cambios = _solo_permitidos(campos, CAMPOS_USUARIO_EDITABLES)
        if not cambios:
            return self.get_usuario(id)
        return _primera(self._cuentas().update(cambios).eq("id", id).execute())

    def actualizar_password(self, id, password_hash, debe_cambiar=False):
        cambios = {"password": password_hash, "debe_cambiar_password": bool(debe_cambiar)}
        return _primera(self._cuentas().update(cambios).eq("id", id).execute())

    def registrar_acceso(self, id):
        ahora = datetime.now(timezone.utc).isoformat()
        return _primera(
            self._cuentas().update({"ultimo_acceso": ahora}).eq("id", id).execute()
        )

    def set_activo(self, id, activo):
        return _primera(
            self._cuentas().update({"activo": bool(activo)}).eq("id", id).execute()
        )

    def contar_admins_activos(self):
        respuesta = (
            self._tabla("Usuarios").select("id")
            .eq("rol", "Administrador").eq("activo", True).execute()
        )
        return len(_filas(respuesta))

    def username_existe(self, username):
        return self.get_usuario_por_username(username) is not None
