"""Rutinas de un paciente y catalogo de ejercicios para armarlas."""

import logging

from flask import Blueprint, abort, current_app, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import owns_paciente, roles_required
from app.blueprints import _advertencias
from app.blueprints._ficha import opciones, render_ficha, rutina_autorizada, url_ficha, valores_de_rutina
from app.constants import (CATEGORIAS_EJERCICIO, EJERCICIOS_CAMARA, MSG_CARGA_ERROR, MSG_GUARDADO_ERROR, MSG_REVISA,
                           OBJETIVOS_RUTINA)
from app.forms.pacientes import RutinaForm
from app.forms.rutinas import AgregarEjercicioForm, MoverEjercicioForm
from app.pagina import SCRIPTS_CAMARA, pagina, videos_de_ayuda
from app.repositories import get_repo
from app.services import evaluacion, frases_guia
from app.services.ejercicios import consulta_de_biblioteca
from app.services.rutinas import plan_mover

log = logging.getLogger(__name__)
bp = Blueprint("rutinas", __name__)


@bp.route("/paciente/<int:id_paciente>/rutinas", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
@owns_paciente
def nueva(id_paciente):
    form = RutinaForm(request.form)
    paciente = get_repo().get_paciente(id_paciente)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return render_ficha(paciente, "rutinas", status=400,
                            val_rutina=forms.valores(form), err_rutina=forms.errores(form))
    try:
        get_repo().crear_rutina({**form.datos(), "fk_id_paciente": id_paciente, "creado_por": current_user.id})
    except Exception:
        log.exception("Error al crear una rutina del paciente %s", id_paciente)
        flash(MSG_GUARDADO_ERROR, "danger")
        return render_ficha(paciente, "rutinas", status=500, val_rutina=forms.valores(form))
    flash("Rutina creada.", "success")
    return redirect(url_ficha(id_paciente, "rutinas"))


@bp.route("/rutina/<int:id_rutina>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def editar(id_rutina):
    rutina = rutina_autorizada(id_rutina)
    id_paciente = rutina.get("fk_id_paciente")

    def pantalla(valores, errores, status=200):
        paciente = get_repo().get_paciente(id_paciente)
        return pagina("RutinaEditar", "Editar rutina", rutina={"id": rutina["id"], "titulo": rutina.get("titulo")}, valores=valores,
                      errores=errores, objetivos_rutina=opciones(OBJETIVOS_RUTINA),
                      paciente={"nombre_completo": paciente.get("nombre_completo")},
                      url_ficha=url_ficha(id_paciente, "rutinas")), status

    if request.method == "GET":
        return pantalla(valores_de_rutina(rutina), {})
    form = RutinaForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return pantalla(forms.valores(form), forms.errores(form), status=400)
    try:
        get_repo().actualizar_rutina(id_rutina, form.datos())
    except Exception:
        log.exception("Error al editar la rutina %s", id_rutina)
        flash(MSG_GUARDADO_ERROR, "danger")
        return pantalla(forms.valores(form), {}, status=500)
    flash("Rutina actualizada.", "success")
    return redirect(url_ficha(id_paciente, "rutinas"))


@bp.route("/rutina/<int:id_rutina>/eliminar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def eliminar(id_rutina):
    id_paciente = rutina_autorizada(id_rutina).get("fk_id_paciente")
    try:
        get_repo().eliminar_rutina(id_rutina)
    except Exception:
        log.exception("Error al eliminar la rutina %s", id_rutina)
        flash("No pudimos eliminar la rutina. Intenta de nuevo.", "danger")
    else:
        flash("Rutina eliminada.", "success")
    return redirect(url_ficha(id_paciente, "rutinas"))


def _pagina_ejercicios(id_rutina, rutina, status=200):
    """Ejercicios de la rutina (ordenados) y catalogo para agregar mas."""
    id_paciente = rutina.get("fk_id_paciente")
    repo = get_repo()
    en_rutina, catalogo = [], []
    q = (request.args.get("q") or "").strip()[:100]
    texto, categoria = consulta_de_biblioteca(q, request.args.get("categoria"))
    try:
        en_rutina = repo.listar_ejercicios_de_rutina(id_rutina)
        catalogo = repo.listar_ejercicios(texto, categoria)
    except Exception:
        log.exception("Error al cargar los ejercicios de la rutina %s", id_rutina)
        flash(MSG_CARGA_ERROR, "danger")
        status = 500
    paciente = repo.get_paciente(id_paciente)
    # De cada ejercicio solo lo que muestra la pantalla.
    en_rutina = [{"id": i["id"], "ejercicio": {k: (i.get("ejercicio") or {}).get(k) for k in ("nombre", "tipo", "tipo_evaluacion")}}
                 for i in en_rutina]
    catalogo = [{k: e.get(k) for k in ("id", "nombre", "tipo", "grupo_muscular")} for e in catalogo]
    return pagina("RutinaEjercicios", "Ejercicios de la rutina", css=["css/paciente.css"], en_rutina=en_rutina, ejercicios=catalogo,
                  q=q, categoria=categoria or "", hay_filtros=bool(texto or categoria),
                  categorias=dict(CATEGORIAS_EJERCICIO),
                  opciones_categoria=[{"valor": k, "etiqueta": v} for k, v in CATEGORIAS_EJERCICIO],
                  rutina={"id": rutina["id"], "titulo": rutina.get("titulo")},
                  paciente={"nombre_completo": paciente.get("nombre_completo")},
                  url_ficha=url_ficha(id_paciente, "rutinas")), status


@bp.route("/seleccionar_ejercicio/<int:id_rutina>", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def seleccionar_ejercicio(id_rutina):
    return _pagina_ejercicios(id_rutina, rutina_autorizada(id_rutina))


def _volver(id_rutina):
    return redirect(url_for("rutinas.seleccionar_ejercicio", id_rutina=id_rutina))


@bp.route("/rutina/<int:id_rutina>/ejercicios", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def agregar_ejercicio(id_rutina):
    rutina = rutina_autorizada(id_rutina)
    form = AgregarEjercicioForm(request.form)
    if not form.validate():
        flash(forms.errores(form)["fkIdEjercicio"], "danger")
        return _volver(id_rutina)
    repo = get_repo()
    try:
        ejercicio = repo.get_ejercicio(form.id_ejercicio())
        if ejercicio is None:
            flash("Ese ejercicio ya no está en la biblioteca.", "warning")
            return _volver(id_rutina)
        repo.agregar_ejercicio_a_rutina(id_rutina, ejercicio["id"])
    except Exception:
        log.exception("Error al agregar el ejercicio a la rutina %s", id_rutina)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _volver(id_rutina)
    flash(f"«{ejercicio.get('nombre')}» agregado a la rutina.", "success")
    aviso = _advertencias.para(repo.get_paciente(rutina.get("fk_id_paciente")), [ejercicio["id"]])
    if aviso:
        flash(aviso, "warning")          # HU-11: informa pero ya se guardo; la decision es del kinesiologo
    return _volver(id_rutina)


def _item_de(id_rutina, id_item):
    """Item de la rutina; 404 si no existe o es de otra rutina (no se confía en la URL)."""
    item = get_repo().get_item_de_rutina(id_item)
    if item is None or str(item.get("fk_id_rutina")) != str(id_rutina):
        abort(404)
    return item


@bp.route("/rutina/<int:id_rutina>/ejercicios/<int:id_item>/quitar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def quitar_ejercicio(id_rutina, id_item):
    rutina_autorizada(id_rutina)
    _item_de(id_rutina, id_item)
    try:
        get_repo().quitar_ejercicio_de_rutina(id_item)
    except Exception:
        log.exception("Error al quitar el item %s de la rutina %s", id_item, id_rutina)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("Ejercicio quitado de la rutina.", "success")
    return _volver(id_rutina)


@bp.route("/rutina/<int:id_rutina>/ejercicios/<int:id_item>/mover", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def mover_ejercicio(id_rutina, id_item):
    rutina_autorizada(id_rutina)
    _item_de(id_rutina, id_item)
    form = MoverEjercicioForm(request.form)
    if not form.validate():
        abort(400)
    repo = get_repo()
    try:
        plan = plan_mover(repo.listar_ejercicios_de_rutina(id_rutina), id_item, form.direccion.data)
        if plan and plan[0] == "fijar":
            repo.fijar_orden_de_item(plan[1], plan[2])
        elif plan:
            repo.renumerar_rutina(id_rutina, plan[1])
    except Exception:
        log.exception("Error al mover el item %s de la rutina %s", id_item, id_rutina)
        flash(MSG_GUARDADO_ERROR, "danger")
    return _volver(id_rutina)


@bp.route("/rutina/<int:id_rutina>/ejercicios/<int:id_item>/evaluar", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def evaluar(id_rutina, id_item):
    """Abre la cámara para evaluar un ejercicio de la rutina.

    El ``id_item`` ya identifica rutina, paciente y ejercicio: no hay parámetros que
    el usuario pueda cambiar para evaluar otro ejercicio. El tipo de movimiento sale
    del catálogo (no del navegador) y viaja firmado hacia el canal de tiempo real."""
    rutina = rutina_autorizada(id_rutina)
    item = _item_de(id_rutina, id_item)
    repo = get_repo()
    ejercicio = repo.get_ejercicio(item["fk_id_ejercicio"])
    if ejercicio is None:
        abort(404)
    tipo = ejercicio.get("tipo_evaluacion")
    if tipo not in dict(EJERCICIOS_CAMARA):
        flash(f"«{ejercicio.get('nombre')}» aún no se evalúa con cámara. "
              "Un administrador puede asociarle un movimiento en la biblioteca de ejercicios.", "warning")
        return _volver(id_rutina)
    paciente = repo.get_paciente(rutina["fk_id_paciente"])
    token = evaluacion.emitir(
        current_app.secret_key, usuario=current_user.id, paciente=paciente["id_paciente"], rutina=id_rutina,
        item=id_item, ejercicio=ejercicio["id"], tipo=tipo,
        autoriza_video=True if paciente.get("autoriza_video") else None)       # ya cargo la ficha: la bandera evita leerla al iniciar la sesion
    contexto = {"paciente": {"id_paciente": paciente["id_paciente"], "nombre_completo": paciente.get("nombre_completo")},
                "rutina": {"titulo": rutina.get("titulo")}, "ejercicio": {"nombre": ejercicio.get("nombre")}, "tipo": tipo,
                "tipo_nombre": dict(EJERCICIOS_CAMARA)[tipo],
                "url_rutina": url_for("rutinas.seleccionar_ejercicio", id_rutina=id_rutina)}
    return pagina("EvaluacionKine", f"Evaluar: {ejercicio.get('nombre')}", css=["css/camara.css"], scripts=SCRIPTS_CAMARA,
                  contexto=contexto, token=token, frases=frases_guia.para_el_navegador(), videos=videos_de_ayuda())
