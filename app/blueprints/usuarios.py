"""Administracion de cuentas (solo Administrador)."""

import logging
from dataclasses import replace

from flask import Blueprint, flash, make_response, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import hash_password, roles_required
from app.constants import MSG_GUARDADO_ERROR, MSG_REVISA, MSG_USUARIO_NO_ENCONTRADO
from app.forms.usuarios import UsuarioEditarForm, UsuarioNuevoForm
from app.pagina import pagina
from app.repositories import get_repo
from app.services import usuarios as servicio
from app.services.usuarios import ParametrosListado
from app.utils.web import sin_cache

log = logging.getLogger(__name__)
bp = Blueprint("usuarios", __name__, url_prefix="/usuarios")

_OPCIONES_ROL = (
    {"valor": "Kinesiologo", "etiqueta": "Kinesiólogo", "descripcion": "Gestiona pacientes y sesiones."},
    {"valor": "Administrador", "etiqueta": "Administrador", "descripcion": "Gestiona usuarios y ejercicios."},
)


def _url_listado(p, **cambios):
    p = replace(p, **cambios)
    valores = {"q": p.q, "rol": p.rol, "estado": p.estado, "orden": p.orden,
               "pagina": "" if p.pagina == 1 else p.pagina}
    return url_for("usuarios.listar", **{k: v for k, v in valores.items() if v not in ("", None)})


def _url_orden(p, clave):
    activo_asc = (p.clave, p.direccion) == (clave, "asc")
    return _url_listado(p, pagina=1, orden=f"-{clave}" if activo_asc else clave)


def _fila(u, yo, admins_activos):
    es_admin_activo = u.get("rol") == "Administrador" and u.get("activo", True)
    return {
        "id": u["id"], "nombre": u.get("nombre_completo") or u.get("username"),
        "username": u.get("username"), "rol": u.get("rol"), "activo": bool(u.get("activo", True)),
        "ultimo_acceso": u.get("ultimo_acceso"), "es_propio": str(u["id"]) == yo,
        "es_ultimo_admin": bool(es_admin_activo and admins_activos <= 1),
    }


def _contexto_listado():
    repo = get_repo()
    p = ParametrosListado.desde_args(request.args)
    resultado = servicio.listar_usuarios(repo, p)
    p = replace(p, pagina=resultado.pagina)
    admins_activos = repo.contar_admins_activos()
    yo = str(current_user.id)
    n, total = resultado.pagina, resultado.paginas_total
    return {
        "filas": [_fila(u, yo, admins_activos) for u in resultado.usuarios],
        "total": resultado.total, "q": p.q, "rol": p.rol, "estado": p.estado,
        "orden": {"clave": p.clave, "dir": p.direccion},
        "hay_filtros": bool(p.q or p.rol or p.estado),
        "url_orden_nombre": _url_orden(p, "nombre"),
        "url_orden_ultimo": _url_orden(p, "ultimo_acceso"),
        "url_limpiar": url_for("usuarios.listar"),
        "pagina": n, "paginas_total": total,
        "paginas": [{"n": i, "url": _url_listado(p, pagina=i), "actual": i == n} for i in range(1, total + 1)],
        "url_anterior": _url_listado(p, pagina=n - 1) if n > 1 else None,
        "url_siguiente": _url_listado(p, pagina=n + 1) if n < total else None,
    }


def _contexto_listado_vacio():
    return {
        "filas": [], "total": 0, "q": "", "rol": "", "estado": "", "orden": {"clave": "", "dir": "asc"},
        "hay_filtros": False, "url_orden_nombre": "#", "url_orden_ultimo": "#",
        "url_limpiar": url_for("usuarios.listar"), "pagina": 1, "paginas_total": 1, "paginas": [],
        "url_anterior": None, "url_siguiente": None, "error_carga": True,
    }


def _render_listado(clave_temporal=None, usuario_clave=None):
    """Lista de usuarios; con ``clave_temporal`` la respuesta no se guarda en cache."""
    status = 200
    try:
        contexto = _contexto_listado()
    except Exception:
        log.exception("Error al listar usuarios")
        contexto = _contexto_listado_vacio()
        if clave_temporal:
            flash("La cuenta ya se actualizó, pero no pudimos mostrar la lista. Anota la contraseña temporal.", "warning")
        else:
            flash("No pudimos cargar los usuarios. Intenta de nuevo.", "danger")
            status = 500
    respuesta = make_response(pagina("UsuariosLista", "Usuarios", clave_temporal=clave_temporal, usuario_clave=usuario_clave, **contexto), status)
    return sin_cache(respuesta) if clave_temporal else respuesta


def _render_form(modo, valores, errores=None, usuario=None, status=200):
    es_ultimo = bool(usuario) and servicio.es_admin_unico(get_repo(), usuario)
    # De la fila de la base solo salen los datos que la pantalla muestra (la fila trae también el hash de la contraseña).
    ficha = ({k: usuario.get(k) for k in ("id", "nombre_completo", "username", "rol", "activo", "creado_en", "ultimo_acceso")}
             if usuario else None)
    return pagina(
        "UsuarioForm", "Nuevo usuario" if modo == "nuevo" else "Editar usuario", modo=modo, valores=valores, errores=errores or {},
        usuario=ficha, es_propio=bool(usuario) and str(usuario["id"]) == str(current_user.id),
        es_ultimo_admin=es_ultimo, rol_bloqueado=es_ultimo, opciones_rol=list(_OPCIONES_ROL),
    ), status


def _usuario_o_aviso(id_usuario):
    usuario = get_repo().get_usuario(id_usuario)
    if usuario is not None and usuario.get("rol") == "Paciente":
        usuario = None          # la cuenta de una persona mayor no se administra desde aqui
    if usuario is None:
        flash(MSG_USUARIO_NO_ENCONTRADO, "warning")
    return usuario


def _nombre(usuario):
    return usuario.get("nombre_completo") or usuario.get("username")


def _pacientes_a_cargo(usuario):
    """Cuantas fichas activas tiene a su nombre un kinesiologo (0 para otros roles o si no se pudo contar)."""
    if usuario.get("rol") != "Kinesiologo":
        return 0
    try:
        return len(get_repo().como_servicio().listar_pacientes_de(usuario["id"]))
    except Exception:
        log.exception("No se pudieron contar los pacientes del usuario %s", usuario.get("id"))
        return 0


def _username_ya_existe(repo, username):
    try:
        return repo.username_existe(username)
    except Exception:
        return False


@bp.route("", methods=["GET"])
@login_required
@roles_required("Administrador")
def listar():
    return _render_listado()


@bp.route("/nuevo", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def nuevo():
    if request.method == "GET":
        return _render_form("nuevo", {"nombre_completo": "", "username": "", "rol": ""})
    form = UsuarioNuevoForm(request.form)
    form.validate()
    errores = forms.errores(form)
    repo = get_repo()
    if "username" not in errores and repo.username_existe(form.username.data):
        errores["username"] = "Ese usuario ya existe. Elige otro."
    valores = forms.valores(form)
    if errores:
        flash(MSG_REVISA, "danger")
        return _render_form("nuevo", valores, errores, status=400)
    nombre, username = form.nombre_completo.data, form.username.data
    clave = servicio.contrasena_temporal_para(username)
    try:
        repo.crear_usuario(username, hash_password(clave), form.rol.data, nombre, debe_cambiar_password=True)
    except Exception:
        # Dos altas casi a la vez (doble clic): la segunda choca con la restriccion de unicidad de la base.
        if _username_ya_existe(repo, username):
            flash(MSG_REVISA, "danger")
            return _render_form("nuevo", valores, {"username": "Ese usuario ya existe. Elige otro."}, status=400)
        log.exception("Error al crear el usuario %s", username)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_form("nuevo", valores, status=500)
    flash(f"Usuario creado: {nombre}.", "success")
    return _render_listado(clave_temporal=clave, usuario_clave=nombre)


@bp.route("/<int(max=2147483647):id_usuario>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def editar(id_usuario):
    usuario = _usuario_o_aviso(id_usuario)
    if usuario is None:
        return redirect(url_for("usuarios.listar"))
    if request.method == "GET":
        return _render_form("editar", {"nombre_completo": usuario.get("nombre_completo") or "",
                                       "username": usuario.get("username"), "rol": usuario.get("rol")},
                            usuario=usuario)
    datos = request.form.copy()
    if not datos.get("rol"):
        datos["rol"] = usuario.get("rol") or ""
    form = UsuarioEditarForm(datos)
    valores = {**forms.valores(form), "username": usuario.get("username")}
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return _render_form("editar", valores, forms.errores(form), usuario=usuario, status=400)
    nombre, rol = form.nombre_completo.data, form.rol.data
    if rol != "Administrador" and servicio.es_admin_unico(get_repo(), usuario):
        flash("Debe quedar al menos un administrador activo.", "warning")
        return redirect(url_for("usuarios.editar", id_usuario=id_usuario))
    n = _pacientes_a_cargo(usuario) if rol != usuario.get("rol") else 0
    if n:
        # Solo el kinesiologo ve y atiende fichas: cambiarle el rol las dejaria a cargo de alguien que no puede abrirlas.
        flash(f"No se puede cambiar el rol: {_nombre(usuario)} tiene {n} paciente{'s' if n != 1 else ''} a su cargo. "
              "Pasa esas fichas a otro kinesiólogo primero.", "warning")
        return redirect(url_for("usuarios.editar", id_usuario=id_usuario))
    try:
        get_repo().actualizar_usuario(id_usuario, nombre_completo=nombre, rol=rol)
    except Exception:
        log.exception("Error al editar el usuario %s", id_usuario)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_form("editar", valores, usuario=usuario, status=500)
    flash("Cambios guardados.", "success")
    if str(id_usuario) == str(current_user.id) and rol != "Administrador":
        return redirect(url_for("perfil.ver"))
    return redirect(url_for("usuarios.listar"))


def _cambiar_estado(id_usuario, activo, error_log):
    try:
        get_repo().set_activo(id_usuario, activo)
    except Exception:
        log.exception(error_log, id_usuario)
        flash(MSG_GUARDADO_ERROR, "danger")
        return False
    return True


@bp.route("/<int(max=2147483647):id_usuario>/desactivar", methods=["POST"])
@login_required
@roles_required("Administrador")
def desactivar(id_usuario):
    usuario = _usuario_o_aviso(id_usuario)
    if usuario is None:
        return redirect(url_for("usuarios.listar"))
    if str(id_usuario) == str(current_user.id):
        flash("No puedes desactivar tu propia cuenta.", "warning")
    elif servicio.es_admin_unico(get_repo(), usuario):
        flash("No puedes desactivar al único administrador activo.", "warning")
    elif _cambiar_estado(id_usuario, False, "Error al desactivar el usuario %s"):
        flash(f"Usuario desactivado: {_nombre(usuario)}.", "success")
        n = _pacientes_a_cargo(usuario)
        if n:
            flash(f"Tiene {n} paciente{'s' if n != 1 else ''} a su cargo: no podrán atenderse hasta que reactives la cuenta.", "warning")
    return redirect(url_for("usuarios.listar"))


@bp.route("/<int(max=2147483647):id_usuario>/reactivar", methods=["POST"])
@login_required
@roles_required("Administrador")
def reactivar(id_usuario):
    usuario = _usuario_o_aviso(id_usuario)
    if usuario is None:
        return redirect(url_for("usuarios.listar"))
    if _cambiar_estado(id_usuario, True, "Error al reactivar el usuario %s"):
        flash(f"Usuario reactivado: {_nombre(usuario)}.", "success")
    return redirect(url_for("usuarios.listar"))


@bp.route("/<int(max=2147483647):id_usuario>/restablecer", methods=["POST"])
@login_required
@roles_required("Administrador")
def restablecer(id_usuario):
    usuario = _usuario_o_aviso(id_usuario)
    if usuario is None:
        return redirect(url_for("usuarios.listar"))
    if str(id_usuario) == str(current_user.id):
        flash("Para cambiar tu contraseña ve a Mi perfil.", "warning")
        return redirect(url_for("usuarios.listar"))
    clave = servicio.contrasena_temporal_para(usuario.get("username"))
    try:
        get_repo().actualizar_password(id_usuario, hash_password(clave), debe_cambiar=True)
    except Exception:
        log.exception("Error al restablecer la contrasena del usuario %s", id_usuario)
        flash("No pudimos restablecer la contraseña. No se hizo ningún cambio.", "danger")
        return redirect(url_for("usuarios.listar"))
    flash(f"Contraseña restablecida para {_nombre(usuario)}.", "success")
    return _render_listado(clave_temporal=clave, usuario_clave=_nombre(usuario))
