"""Catalogo de ejercicios (solo Administrador)."""

import logging

from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app import vision_perfiles as VP
from app.auth import roles_required
from app.constants import (CATEGORIAS_EJERCICIO, EJERCICIOS_CAMARA, MSG_GUARDADO_ERROR, MSG_REVISA,
                           UNIDADES_DOSIS)
from app.forms.ejercicios import EjercicioForm
from app.pagina import pagina
from app.repositories import get_repo
from app.services.ejercicios import consulta_de_biblioteca

log = logging.getLogger(__name__)
bp = Blueprint("ejercicios", __name__)

_VALORES_VACIOS = {"nombre": "", "tipo": "", "descripcion": "", "unidadDosis": "repeticiones", "cantidadBase": "",
                   "porLado": "", "usaTobillera": "", "equipamiento": "", "grupoMuscular": "", "linkVideo": "",
                   "tipoEvaluacion": ""}


def _valores_de(ejercicio):
    return {"nombre": ejercicio.get("nombre") or "", "tipo": ejercicio.get("tipo") or "",
            "descripcion": ejercicio.get("descripcion") or "",
            "unidadDosis": ejercicio.get("unidad_dosis") or "repeticiones",
            "cantidadBase": str(ejercicio.get("cantidad_base") or ""),
            "porLado": "y" if ejercicio.get("por_lado") else "",
            "usaTobillera": "y" if ejercicio.get("usa_tobillera") else "",
            "equipamiento": ejercicio.get("equipamiento") or "",
            "grupoMuscular": ejercicio.get("grupo_muscular") or "",
            "linkVideo": ejercicio.get("link_video") or "",
            "tipoEvaluacion": ejercicio.get("tipo_evaluacion") or ""}


def _contexto_form(valores, errores):
    return {"valores": valores, "errores": errores,
            "opciones_categoria": [{"valor": k, "etiqueta": v} for k, v in CATEGORIAS_EJERCICIO],
            "opciones_unidad": [{"valor": k, "etiqueta": v} for k, v in UNIDADES_DOSIS],
            "opciones_evaluacion": [{"valor": "", "etiqueta": "Ninguna (aún no se evalúa con cámara)"}]
            + [{"valor": k, "etiqueta": v} for k, v in EJERCICIOS_CAMARA]}


def _contexto_incompatibilidades(repo, id_ejercicio):
    """Limitaciones del catalogo y las que este ejercicio tiene marcadas como no aptas (HU-11)."""
    try:
        marcadas = {i["fk_id_limitacion"]: i.get("motivo") or "" for i in repo.listar_incompatibilidades_de_ejercicio(id_ejercicio)}
        return {"limitaciones": repo.listar_limitaciones(), "marcadas": marcadas}
    except Exception:
        log.exception("Error al cargar las incompatibilidades del ejercicio %s", id_ejercicio)
        return {"limitaciones": [], "marcadas": {}}


# Movimientos de la cámara con umbrales ya calibrados con personas (docs/calibracion_otago.md); hoy ninguno.
CALIBRADOS = frozenset(p.clave for p in VP.PERFILES.values() if p.calibrado)


def _resumen(e):
    """De cada ejercicio solo lo que muestra la tabla."""
    return {k: e.get(k) for k in ("id", "nombre", "tipo", "cantidad_base", "unidad_dosis", "por_lado", "tipo_evaluacion")}


def _render_listado(valores=None, errores=None, status=200):
    q = (request.args.get("q") or "").strip()[:100]
    categoria = request.args.get("categoria") or ""
    texto, tipo = consulta_de_biblioteca(q, categoria)
    try:
        ejercicios = get_repo().listar_ejercicios(texto, tipo)
    except Exception:
        log.exception("Error al listar los ejercicios")
        ejercicios, status = [], 500
        flash("No pudimos cargar los ejercicios. Intenta de nuevo.", "danger")
    return pagina("EjerciciosLista", "Ejercicios", ejercicios=[_resumen(e) for e in ejercicios],
                  q=q, categoria=tipo or "", hay_filtros=bool(texto or tipo),
                  categorias=dict(CATEGORIAS_EJERCICIO), calibrados=sorted(CALIBRADOS),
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
    en_capsulas = repo.contar_capsulas_con_ejercicio(id_ejercicio)
    if en_capsulas:
        plural = "cápsula" if en_capsulas == 1 else "cápsulas"
        flash(f"No se puede eliminar: el ejercicio está en {en_capsulas} {plural}. Los kinesiólogos deben quitarlo de ellas primero.",
              "warning")
        return redirect(url_for("ejercicios.listar"))
    if repo.contar_grabaciones_con_ejercicio(id_ejercicio):
        flash("No se puede eliminar: hay videos de sesiones guardados con este ejercicio.", "warning")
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

    def pantalla(valores, errores, status=200):
        incompatibilidades = _contexto_incompatibilidades(repo, id_ejercicio)
        incompatibilidades["limitaciones"] = [{"id": lim["id"], "nombre": lim["nombre"]} for lim in incompatibilidades["limitaciones"]]
        return pagina("EjercicioEditar", "Editar ejercicio", ejercicio={"id": ejercicio["id"], "nombre": ejercicio.get("nombre")},
                      **incompatibilidades, **_contexto_form(valores, errores)), status

    if request.method == "GET":
        return pantalla(_valores_de(ejercicio), {})
    form = EjercicioForm(request.form)
    if not form.validate():
        flash(MSG_REVISA, "danger")
        return pantalla(forms.valores(form), forms.errores(form))
    # El autor original no cambia al editar.
    datos = {k: v for k, v in form.datos().items() if k != "fk_id_usuario"}
    try:
        repo.actualizar_ejercicio(id_ejercicio, datos)
    except Exception:
        log.exception("Error al editar el ejercicio %s", id_ejercicio)
        flash(MSG_GUARDADO_ERROR, "danger")
        return pantalla(forms.valores(form), {}, status=500)
    flash(f"Ejercicio «{form.nombre.data}» actualizado.", "success")
    return redirect(url_for("ejercicios.listar"))


@bp.route("/editar_ejercicio/<int:id_ejercicio>/incompatibilidades", methods=["POST"])
@login_required
@roles_required("Administrador")
def incompatibilidades(id_ejercicio):
    """HU-11: define para que limitaciones NO es apto este ejercicio. Lo que se marca lo dicta el cliente, no el equipo:
    el sistema solo lo guarda y avisa al kinesiologo (sin bloquear) cuando lo incluye para un paciente con esa limitacion."""
    repo = get_repo()
    if repo.get_ejercicio(id_ejercicio) is None:
        abort(404)
    items = []
    for limitacion in repo.listar_limitaciones():             # solo ids del catalogo: nada que llegue del navegador se guarda
        if request.form.get(f"lim_{limitacion['id']}") == "1":
            motivo = (request.form.get(f"motivo_{limitacion['id']}") or "").strip()[:200]
            items.append({"fk_id_limitacion": limitacion["id"], "motivo": motivo or None})
    try:
        repo.definir_incompatibilidades(id_ejercicio, items, current_user.id)
    except Exception:
        log.exception("Error al guardar las incompatibilidades del ejercicio %s", id_ejercicio)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        flash("Quedó guardado para qué limitaciones no es apto este ejercicio." if items else "Este ejercicio ya no figura como no apto para ninguna limitación.", "success")
    return redirect(url_for("ejercicios.editar", id_ejercicio=id_ejercicio))
