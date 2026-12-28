"""Programa del paciente: que capsula tiene asignada, con que vigencia y con que frecuencia."""

import logging
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints._ficha import render_ficha, url_ficha
from app.constants import FRECUENCIA_OTAGO, MSG_GUARDADO_ERROR, MSG_REVISA
from app.forms.capsulas import AsignacionForm
from app.pagina import SCRIPTS_RECORRIDO, pagina
from app.repositories import get_repo
from app.auth import hash_password
from app.blueprints import _advertencias, _recorrido
from app.services import acceso_paciente, frases_guia
from app.services import asignaciones as reglas
from app.settings import get_settings
from app.utils import formato
from app.utils.formato import a_fecha
from app.utils.web import sin_cache

log = logging.getLogger(__name__)
bp = Blueprint("programa", __name__)

_VALORES_VACIOS = {"fkIdCapsula": "", "fechaInicio": "", "fechaTermino": "", "frecuenciaSemanal": str(FRECUENCIA_OTAGO)}


def valores_vacios():
    return {**_VALORES_VACIOS, "fechaInicio": formato.hoy().isoformat()}


def _volver_con_error(id_paciente, paciente, valores, errores, status=400):
    return render_ficha(paciente, "programa", status=status, val_asignacion=valores, err_asignacion=errores)


@bp.route("/paciente/<int:id_paciente>/programa", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def asignar(id_paciente):
    repo = get_repo()
    paciente = repo.get_paciente(id_paciente)
    form = AsignacionForm(request.form)
    valido = form.validate()
    valores, errores = forms.valores(form), forms.errores(form)
    hoy = formato.hoy()

    capsula = repo.get_capsula(int(form.fkIdCapsula.data)) if form.fkIdCapsula.data and not errores.get("fkIdCapsula") else None
    if not errores.get("fkIdCapsula") and (capsula is None or capsula.get("archivada_en")
                                                or str(capsula.get("fk_id_usuario")) != str(current_user.id)):
        errores["fkIdCapsula"] = "Selecciona una de tus cápsulas."       # solo se asignan las propias
    inicio, termino = a_fecha(form.fechaInicio.data), a_fecha(form.fechaTermino.data)
    if valido and not errores:
        mensaje = reglas.error_de_fechas(inicio, termino, hoy)
        if mensaje:
            errores["fechaInicio" if mensaje.startswith("La fecha de inicio") else "fechaTermino"] = mensaje
        else:
            choque = reglas.solapada_con(inicio, termino, repo.listar_asignaciones_de(id_paciente))
            if choque:
                errores["fechaInicio"] = (f"El paciente ya tiene la cápsula «{(choque.get('Capsulas') or {}).get('nombre', '')}» "
                                          f"del {reglas.descripcion_rango(choque)}. Las fechas no pueden solaparse.")
    if not valido or errores:
        flash(MSG_REVISA, "danger")
        return _volver_con_error(id_paciente, paciente, valores, errores)
    try:
        repo.crear_asignacion({"fk_id_capsula": capsula["id"], "fk_id_paciente": id_paciente,
                               "fecha_inicio": inicio.isoformat(), "fecha_termino": termino.isoformat(),
                               "frecuencia_semanal": form.frecuenciaSemanal.data, "creado_por": current_user.id})
    except Exception as error:
        if reglas.es_solapamiento(error):       # dos asignaciones a la vez: la base tiene la ultima palabra
            flash("Ese paciente ya tiene una cápsula en esas fechas.", "danger")
            return _volver_con_error(id_paciente, paciente, valores,
                                     {"fechaInicio": "Las fechas se solapan con otra cápsula del paciente."})
        log.exception("Error al asignar la capsula %s al paciente %s", capsula["id"], id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _volver_con_error(id_paciente, paciente, valores, {}, status=500)
    flash(f"Cápsula «{capsula['nombre']}» asignada.", "success")
    aviso = _advertencias.para(paciente, [i["fk_id_ejercicio"] for i in repo.listar_items_de_capsula(capsula["id"])]) or _advertencias.sin_revisar(paciente)
    if aviso:
        flash(aviso, "warning")          # HU-11: informa pero ya se guardo; la decision es del kinesiologo
    return redirect(url_ficha(id_paciente, "programa"))


def _asignacion_de(id_paciente, id_asignacion):
    """Asignacion del paciente de la URL; 404 si es de otro paciente (no se confia en la URL).

    Devuelve None si ya no existe: pasa cuando se pulsa dos veces «Quitar» o la quito otra pestana; no es un error."""
    asignacion = get_repo().get_asignacion(id_asignacion)
    if asignacion is None:
        return None
    if str(asignacion.get("fk_id_paciente")) != str(id_paciente):
        abort(404)
    return asignacion


def _quitar(id_paciente, id_asignacion):
    """Quita la asignacion YA (en cualquier momento, tambien con el paciente a mitad de su sesion): ver ``reglas.retiro``."""
    asignacion = _asignacion_de(id_paciente, id_asignacion)
    if asignacion is None:
        flash("Esa asignación ya no existe: puede que ya la hayas quitado.", "info")
        return redirect(url_ficha(id_paciente, "programa"))
    try:
        accion = reglas.retirar(get_repo(), asignacion, formato.hoy())
    except Exception:
        log.exception("Error al quitar la asignacion %s", id_asignacion)
        flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "programa"))
    if accion is None:
        flash("Esa asignación ya terminó: queda en el historial y no se puede quitar.", "warning")
    elif accion == "terminar":
        flash("Cápsula quitada. El paciente ya no la verá y sus resultados quedan en el historial.", "success")
    else:
        flash("Asignación quitada.", "success")
    return redirect(url_ficha(id_paciente, "programa"))


@bp.route("/paciente/<int:id_paciente>/programa/<int:id_asignacion>/finalizar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def finalizar(id_paciente, id_asignacion):
    return _quitar(id_paciente, id_asignacion)


@bp.route("/paciente/<int:id_paciente>/programa/<int:id_asignacion>/quitar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def quitar(id_paciente, id_asignacion):
    """Quita una asignacion futura o en curso (la vigente termina de inmediato y queda en el historial)."""
    return _quitar(id_paciente, id_asignacion)


# ------------------------------------------------------ acceso de la persona mayor (HU-12)
def _enlace_publico(codigo):
    """Enlace que se le entrega a la persona. Se arma con la direccion publica configurada (``URL_PUBLICA``) y no con la
    cabecera Host de la peticion, que la manda quien la hace (un enlace con otro dominio llevaria el codigo a un tercero)."""
    ruta = url_for("ingreso.enlace", codigo=codigo)
    base = (get_settings().url_publica or request.host_url).rstrip("/")
    return base + ruta



@bp.route("/paciente/<int:id_paciente>/acceso", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def generar_acceso(id_paciente):
    """Crea (o renueva) el codigo de acceso de la persona mayor y lo muestra UNA sola vez (en la respuesta, sin cache):
    en la base solo queda su huella. Si ya tenia un codigo activo, este lo reemplaza."""
    repo = get_repo()
    paciente = repo.get_paciente(id_paciente)
    try:
        if repo.get_usuario_de_paciente(id_paciente) is None:
            # La contrasena de esta cuenta es azar que nadie conoce: la persona mayor entra solo con el codigo.
            repo.crear_usuario_de_paciente(
                id_paciente, acceso_paciente.nombre_de_usuario(id_paciente),
                hash_password(acceso_paciente.generar_codigo() + acceso_paciente.generar_codigo()),
                paciente.get("nombre_completo") or "Paciente")
        codigo = acceso_paciente.generar_codigo()
        repo.revocar_accesos_de(id_paciente)
        repo.crear_acceso(id_paciente, acceso_paciente.huella(codigo, current_app.secret_key),
                          datetime.now(timezone.utc) + acceso_paciente.VIGENCIA, current_user.id)
    except Exception:
        log.exception("Error al generar el acceso del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "programa"))
    nuevo = {"codigo": acceso_paciente.con_guion(codigo), "enlace": _enlace_publico(codigo)}
    return sin_cache(current_app.make_response(render_ficha(paciente, "programa", acceso_nuevo=nuevo)))


@bp.route("/paciente/<int:id_paciente>/acceso/revocar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def revocar_acceso(id_paciente):
    try:
        get_repo().revocar_accesos_de(id_paciente)
    except Exception:
        log.exception("Error al revocar el acceso del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("El acceso quedó sin efecto: el código anterior ya no sirve.", "success")
    return redirect(url_ficha(id_paciente, "programa"))


@bp.route("/paciente/<int:id_paciente>/voz", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def voz(id_paciente):
    """HU-22: activa o desactiva la guia por voz del paciente. Responde JSON si lo pide el script de la sesion supervisada
    (cambia en vivo, sin recargar) y redirige a la ficha si viene del formulario."""
    cuerpo = request.get_json(silent=True) if request.is_json else None
    activa = (cuerpo.get("activa") if isinstance(cuerpo, dict) else None) if request.is_json else request.form.get("activa") == "1"
    if not isinstance(activa, bool):
        return jsonify({"mensaje": "Valor no válido."}), 400
    try:
        get_repo().set_guia_por_voz(id_paciente, activa)
    except Exception:
        log.exception("Error al cambiar la guia por voz del paciente %s", id_paciente)
        if request.is_json:
            return jsonify({"mensaje": MSG_GUARDADO_ERROR}), 500
        flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_ficha(id_paciente, "programa"))
    if request.is_json:
        return jsonify({"activa": activa})
    flash("La voz quedó " + ("activada." if activa else "desactivada."), "success")
    return redirect(url_ficha(id_paciente, "programa"))


# ------------------------------------------------------ sesion supervisada (HU-17)
@bp.route("/paciente/<int:id_paciente>/supervisada", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def supervisada(id_paciente):
    """El kinesiologo conduce la cápsula vigente del paciente (mismo recorrido, mismo ejecutor; controles suyos)."""
    paciente = get_repo().get_paciente(id_paciente)
    plan = _recorrido.cargar_plan(id_paciente)
    if plan is None or not plan["pasos"]:
        flash("El paciente no tiene una cápsula vigente con ejercicios para conducir.", "warning")
        return redirect(url_ficha(id_paciente, "programa"))
    return pagina("SesionSupervisada", "Sesión supervisada", css=["css/paciente.css"], scripts=SCRIPTS_RECORRIDO,
                  paciente={"id_paciente": paciente["id_paciente"], "nombre_completo": paciente.get("nombre_completo")},
                  capsula={"nombre": plan["capsula"]["nombre"]}, plan=_recorrido.plan_cliente(plan, permite_saltar=True),
                  url_programa=url_ficha(id_paciente, "programa"), frases=frases_guia.para_el_navegador(),
                  voz=paciente.get("guia_por_voz", True) is not False)


@bp.route("/paciente/<int:id_paciente>/supervisada/token", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def supervisada_token(id_paciente):
    return _recorrido.responder_token(id_paciente, "supervisado")


@bp.route("/paciente/<int:id_paciente>/supervisada/paso", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def supervisada_paso(id_paciente):
    return _recorrido.responder_paso("supervisado")
