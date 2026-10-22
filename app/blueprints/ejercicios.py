"""Catalogo de ejercicios (solo Administrador)."""

import logging

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import roles_required
from app.constants import EJERCICIOS_CAMARA, MSG_GUARDADO_ERROR, MSG_REVISA
from app.forms.ejercicios import EjercicioForm
from app.repositories import get_repo

log = logging.getLogger(__name__)
bp = Blueprint("ejercicios", __name__)

TIPOS = ("Aeróbico", "Equilibrio", "Fortalecimiento muscular", "Movilidad")
DIFICULTADES = ("Principiante", "Intermedio", "Avanzado")
_VALORES_VACIOS = {"nombre": "", "tipo": "", "dificultad": "", "equipamiento": "", "grupoMuscular": "",
                   "descripcion": "", "linkVideo": "", "tipoEvaluacion": "", "fkIdLimitacion": "1"}


def _opciones(catalogo, actual):
    """Opciones de un select; si el ejercicio trae un valor fuera del catalogo
    (datos antiguos), se conserva como opcion para no perderlo al guardar."""
    valores = list(catalogo)
    if actual and actual not in valores:
        valores.append(actual)
    return [{"valor": "", "etiqueta": "Sin especificar"}] + [{"valor": v, "etiqueta": v} for v in valores]


def _valores_de(ejercicio):
    return {"nombre": ejercicio.get("nombre") or "", "tipo": ejercicio.get("tipo") or "",
            "dificultad": ejercicio.get("dificultad") or "", "equipamiento": ejercicio.get("equipamiento") or "",
            "grupoMuscular": ejercicio.get("grupo_muscular") or "", "descripcion": ejercicio.get("descripcion") or "",
            "linkVideo": ejercicio.get("link_video") or "",
            "tipoEvaluacion": ejercicio.get("tipo_evaluacion") or "",
            "fkIdLimitacion": str(ejercicio.get("fk_id_limitacion") or "1")}


def _contexto_form(valores, errores):
    return {"valores": valores, "errores": errores,
            "opciones_tipo": _opciones(TIPOS, valores.get("tipo")),
            "opciones_dificultad": _opciones(DIFICULTADES, valores.get("dificultad")),
            "opciones_evaluacion": [{"valor": "", "etiqueta": "Ninguna (aún no se evalúa con cámara)"}]
            + [{"valor": k, "etiqueta": v} for k, v in EJERCICIOS_CAMARA]}


def _render_listado(valores=None, errores=None, status=200):
    try:
        ejercicios = get_repo().listar_ejercicios()
    except Exception:
        log.exception("Error al listar los ejercicios")
        ejercicios, status = [], 500
        flash("No pudimos cargar los ejercicios. Intenta de nuevo.", "danger")
    return render_template("views/admin/CRUDejercicios/listarEjercicios.html", ejercicios=ejercicios,
                           **_contexto_form(valores or dict(_VALORES_VACIOS), errores or {})), status


@bp.route("/listar_ejercicios", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def listar():
    if request.method == "GET":
        return _render_listado()
    form = EjercicioForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return _render_listado(forms.valores(form), forms.errores(form))
    try:
        # El autor es siempre el usuario en sesion, no un valor del formulario.
        get_repo().crear_ejercicio({**form.datos(), "fk_id_usuario": current_user.id})
    except Exception:
        log.exception("Error al crear un ejercicio")
        flash(MSG_GUARDADO_ERROR, "danger")
        return _render_listado(forms.valores(form), {}, status=500)
    flash(f"Ejercicio «{form.nombre.data}» creado.", "success")
    return redirect(url_for("ejercicios.listar"))


@bp.route("/eliminar_ejercicio/<int:id_ejercicio>", methods=["POST"])
@login_required
@roles_required("Administrador")
def eliminar(id_ejercicio):
    repo = get_repo()
    en_uso = repo.contar_rutinas_con_ejercicio(id_ejercicio)
    if en_uso:
        plural = "rutina" if en_uso == 1 else "rutinas"
        flash(f"No se puede eliminar: el ejercicio está en {en_uso} {plural}. Los kinesiólogos deben quitarlo de ellas primero.",
              "warning")
        return redirect(url_for("ejercicios.listar"))
    if repo.contar_registros_con_ejercicio(id_ejercicio):
        flash("No se puede eliminar: hay resultados de evaluaciones guardados con este ejercicio.", "warning")
        return redirect(url_for("ejercicios.listar"))
    try:
        repo.eliminar_ejercicio(id_ejercicio)
    except Exception:
        log.exception("Error al eliminar el ejercicio %s", id_ejercicio)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("Ejercicio eliminado.", "success")
    return redirect(url_for("ejercicios.listar"))


@bp.route("/editar_ejercicio/<int:id_ejercicio>", methods=["GET", "POST"])
@login_required
@roles_required("Administrador")
def editar(id_ejercicio):
    repo = get_repo()
    ejercicio = repo.get_ejercicio(id_ejercicio)
    if ejercicio is None:
        abort(404)

    def pagina(valores, errores, status=200):
        return render_template("views/admin/CRUDejercicios/editarEjercicio.html", ejercicio=ejercicio,
                               **_contexto_form(valores, errores)), status

    if request.method == "GET":
        return pagina(_valores_de(ejercicio), {})
    form = EjercicioForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return pagina(forms.valores(form), forms.errores(form))
    # El autor original no cambia al editar.
    datos = {k: v for k, v in form.datos().items() if k != "fk_id_usuario"}
    try:
        repo.actualizar_ejercicio(id_ejercicio, datos)
    except Exception:
        log.exception("Error al editar el ejercicio %s", id_ejercicio)
        flash(MSG_GUARDADO_ERROR, "danger")
        return pagina(forms.valores(form), {}, status=500)
    flash(f"Ejercicio «{form.nombre.data}» actualizado.", "success")
    return redirect(url_for("ejercicios.listar"))
