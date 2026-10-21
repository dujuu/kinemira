"""Capa de acceso a datos para usuarios, pacientes, sesiones y rutinas.

El repositorio recibe el cliente de Supabase por inyeccion; si no se indica,
usa el cliente de la aplicacion (importado de forma perezosa para que este
modulo se pueda cargar y probar sin arrancar Flask). Los tests pueden:

* construir ``Repositorio(cliente_fake)`` y usarlo directamente, o
* llamar ``set_repo(repo_fake)`` para que ``get_repo()`` lo devuelva a todo el
  codigo de la aplicacion (``set_repo(None)`` restablece el valor por defecto).

Todas las lecturas devuelven ``None`` o ``[]`` cuando no hay resultados.
"""

from datetime import datetime, timezone

CAMPOS_USUARIO_EDITABLES = ("nombre_completo", "rol", "activo", "debe_cambiar_password")
CAMPOS_PACIENTE = (
    "fk_id_kinesiologo", "fk_id_limitacion", "fecha_nacimiento",
    "nombre_completo", "genero", "peso", "estatura",
)

CAMPOS_SESION = ("fk_id_paciente", "fecha", "objetivo", "evaluacion", "comentarios")
CAMPOS_RUTINA = ("fk_id_paciente", "titulo", "objetivo", "duracion", "notas")
CAMPOS_EJERCICIO = (
    "fk_id_usuario", "fk_id_limitacion", "tipo", "dificultad", "equipamiento",
    "grupo_muscular", "descripcion", "link_video", "nombre",
)

CAMPOS_AUDITORIA = (
    "usuario_id", "username", "rol", "accion", "metodo", "ruta", "paciente_id",
    "estado_http", "resultado", "ip", "agente",
)

_CARACTERES_FILTRO = ",()%*\\\"'"


def _filas(respuesta):
    """Normaliza la respuesta de supabase-py a una lista de dicts."""
    datos = getattr(respuesta, "data", None)
    if datos is None and isinstance(respuesta, (tuple, list)) and len(respuesta) > 1:
        datos = respuesta[1]
    if datos is None:
        return []
    if isinstance(datos, dict):
        return [datos]
    return list(datos)


def _primera(respuesta):
    filas = _filas(respuesta)
    return filas[0] if filas else None


def _limpiar_busqueda(texto):
    return "".join(c for c in str(texto) if c not in _CARACTERES_FILTRO).strip()


def _solo_permitidos(datos, permitidos):
    return {k: v for k, v in (datos or {}).items() if k in permitidos}


class Repositorio:
    """Acceso a datos con cliente de Supabase inyectable."""

    def __init__(self, cliente=None):
        self._cliente = cliente

    @property
    def cliente(self):
        if self._cliente is None:
            from app import supabase
            self._cliente = supabase
        return self._cliente

    def _tabla(self, nombre):
        return self.cliente.table(nombre)

    # ------------------------------------------------------------ Usuarios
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

    def listar_usuarios(self, q=None, rol=None, estado=None):
        """Filtra por texto (username/nombre), rol y estado ('activo'/'inactivo')."""
        consulta = self._tabla("Usuarios").select("*")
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

    # ------------------------------------------------------------ Pacientes
    def get_paciente(self, id_paciente):
        if id_paciente is None:
            return None
        return _primera(
            self._tabla("Pacientes").select("*").eq("id_paciente", id_paciente).limit(1).execute()
        )

    def listar_pacientes_de(self, id_kinesiologo, q=None):
        consulta = self._tabla("Pacientes").select("*").eq("fk_id_kinesiologo", id_kinesiologo)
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

    def eliminar_paciente(self, id):
        self._tabla("Pacientes").delete().eq("id_paciente", id).execute()

    # -------------------------------------------------------------- Sesiones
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

    # --------------------------------------------------------------- Rutinas
    def get_rutina(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Rutinas").select("*").eq("id", id).limit(1).execute())

    def listar_rutinas_de(self, id_paciente):
        return _filas(
            self._tabla("Rutinas").select("*").eq("fk_id_paciente", id_paciente).order("id").execute()
        )

    def crear_rutina(self, datos):
        return _primera(self._tabla("Rutinas").insert(_solo_permitidos(datos, CAMPOS_RUTINA)).execute())

    def eliminar_rutina(self, id):
        self._tabla("Rutinas").delete().eq("id", id).execute()

    def get_paciente_id_de_rutina(self, id_rutina):
        rutina = self.get_rutina(id_rutina)
        return rutina.get("fk_id_paciente") if rutina else None

    # ------------------------------------------------------------ Ejercicios
    def listar_ejercicios(self):
        return _filas(self._tabla("Ejercicios").select("*").order("id").execute())

    def get_ejercicio(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Ejercicios").select("*").eq("id", id).limit(1).execute())

    def crear_ejercicio(self, datos):
        fila = _solo_permitidos(datos, CAMPOS_EJERCICIO)
        return _primera(self._tabla("Ejercicios").insert(fila).execute())

    def actualizar_ejercicio(self, id, datos):
        cambios = _solo_permitidos(datos, CAMPOS_EJERCICIO)
        return _primera(self._tabla("Ejercicios").update(cambios).eq("id", id).execute())

    def eliminar_ejercicio(self, id):
        self._tabla("Ejercicios").delete().eq("id", id).execute()

    # ------------------------------------------------------------ Auditoria
    def registrar_auditoria(self, evento):
        """Agrega un registro (la tabla es de solo agregar; ver su migracion)."""
        fila = _solo_permitidos(evento, CAMPOS_AUDITORIA)
        self._tabla("Auditoria").insert(fila, returning="minimal").execute()

    def listar_auditoria(self, usuario_id=None, paciente_id=None, resultado=None,
                         desde=None, hasta_exclusivo=None, offset=0, limite=25):
        """Eventos del mas reciente al mas antiguo; devuelve ``(filas, total)``.

        ``desde`` y ``hasta_exclusivo`` son datetimes con zona (o ISO-8601)."""
        consulta = self._tabla("Auditoria").select("*", count="exact")
        for campo, valor in (("usuario_id", usuario_id), ("paciente_id", paciente_id),
                             ("resultado", resultado)):
            if valor not in (None, ""):
                consulta = consulta.eq(campo, valor)
        if desde is not None:
            consulta = consulta.gte("ocurrido_en", getattr(desde, "isoformat", lambda: desde)())
        if hasta_exclusivo is not None:
            consulta = consulta.lt("ocurrido_en", getattr(hasta_exclusivo, "isoformat", lambda: hasta_exclusivo)())
        respuesta = (consulta.order("ocurrido_en", desc=True).order("id", desc=True)
                     .range(offset, offset + limite - 1).execute())
        return _filas(respuesta), getattr(respuesta, "count", None) or 0


_repo = None


def get_repo():
    """Repositorio compartido de la aplicacion (o el inyectado con set_repo)."""
    global _repo
    if _repo is None:
        _repo = Repositorio()
    return _repo


def set_repo(repo):
    """Reemplaza el repositorio compartido (tests); None lo restablece."""
    global _repo
    _repo = repo
