"""Capsulas de entrenamiento del kinesiologo (privadas de su autor): lista, compositor, duplicar y eliminar.

El compositor no necesita JavaScript propio: cada boton (agregar, quitar, subir, bajar, guardar) envia
el formulario completo con ``accion`` y el servidor vuelve a pintar el estado que recibio. Nada se
guarda hasta ``guardar``, que persiste la secuencia final en una sola operacion (funcion SQL)."""

import logging
from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user, login_required

from app import forms
from app.auth import roles_required
from app.blueprints import _advertencias
from app.constants import (APOYOS, CATEGORIAS_EJERCICIO, MAX_EJERCICIOS_CAPSULA, MSG_CARGA_ERROR, MSG_GUARDADO_ERROR,
                           MSG_REVISA, NIVELES_OTAGO, OBJETIVOS_CAPSULA)
from app.forms.capsulas import CapsulaForm, errores_items, valores_items
from app.pagina import pagina
from app.repositories import get_repo
from app.services import asignaciones
from app.services import capsulas as reglas
from app.utils import formato
from app.utils.formato import numero_texto

log = logging.getLogger(__name__)
bp = Blueprint("capsulas", __name__)


def _capsula_propia(id_capsula):
    """La capsula es privada: 404 si no existe, 403 si es de otro kinesiologo."""
    capsula = get_repo().get_capsula(id_capsula)
    if capsula is None or capsula.get("archivada_en"):
        abort(404)                 # una archivada es una eliminada: ya no existe para el kinesiologo
    if str(capsula.get("fk_id_usuario")) != str(current_user.id):
        abort(403)
    return capsula


def _catalogo():
    repo = get_repo()
    catalogo = {e["id"]: e for e in repo.listar_ejercicios()}
    return catalogo, reglas.niveles_por_ejercicio(repo.listar_niveles())


# ------------------------------------------------------------------- lista
@bp.route("/capsulas", methods=["GET"])
@login_required
@roles_required("Kinesiologo")
def listar():
    repo = get_repo()
    filas, error = [], False
    try:
        lista = repo.listar_capsulas_de(current_user.id)
        items = repo.listar_items_de_capsulas([c["id"] for c in lista])
        catalogo, _ = _catalogo()
        objetivos = dict(OBJETIVOS_CAPSULA)
        en_uso = {}
        for a in repo.listar_asignaciones_activas_de_capsulas([c["id"] for c in lista], formato.hoy().isoformat()):
            en_uso.setdefault(a["fk_id_capsula"], set()).add(a["fk_id_paciente"])
        for c in lista:
            duracion = reglas.duracion_estimada(items.get(c["id"], []), catalogo)
            filas.append({"id": c["id"], "nombre": c["nombre"], "objetivo": objetivos.get(c.get("objetivo"), "Sin objetivo"),
                          "ejercicios": len(items.get(c["id"], [])), "duracion": reglas.duracion_texto(duracion),
                          "modificado_en": c.get("modificado_en"), "en_uso": len(en_uso.get(c["id"], ()))})
    except Exception:
        log.exception("Error al listar las capsulas del usuario %s", current_user.id)
        flash(MSG_CARGA_ERROR, "danger")
        error = True
    return pagina("CapsulasLista", "Cápsulas", filas=filas, error_carga=error), (500 if error else 200)


# --------------------------------------------------------------- compositor
def _fila_de_item(item):
    """Item guardado -> fila de formulario (texto), como si el usuario la hubiera escrito."""
    return {"fkIdEjercicio": str(item["fk_id_ejercicio"]), "series": str(item["series"]), "cantidad": str(item["cantidad"]),
            "descanso": str(item.get("descanso_seg") or 0), "nivel": (item.get("nivel") or "").strip(),
            "apoyo": item.get("apoyo") or "", "tobillera": numero_texto(item.get("tobillera_kg"))}


def _fila_nueva(ejercicio, niveles_de_ejercicio, nivel):
    dosis = reglas.dosis_por_defecto(ejercicio, niveles_de_ejercicio, nivel)
    return {"fkIdEjercicio": str(ejercicio["id"]), "series": dosis["series"], "cantidad": dosis["cantidad"],
            "descanso": dosis["descanso_seg"], "nivel": dosis["nivel"], "apoyo": dosis["apoyo"], "tobillera": ""}


def _aplicar_accion(accion, filas, catalogo, niveles):
    """Aplica agregar / quitar / subir / bajar sobre las filas recibidas (nada se guarda)."""
    if accion == "agregar":
        ejercicio = catalogo.get(reglas._entero(request.form.get("nuevoEjercicio")))
        if ejercicio is None:
            flash("Elige un ejercicio de la lista para agregarlo.", "warning")
        elif len(filas) >= MAX_EJERCICIOS_CAPSULA:
            flash(f"Una cápsula admite hasta {MAX_EJERCICIOS_CAPSULA} ejercicios.", "warning")
        else:
            nivel = request.form.get("nuevoNivel") or ""
            propios = niveles.get(ejercicio["id"], {})
            if nivel and nivel not in propios:
                flash(f"«{ejercicio['nombre']}» no tiene nivel {nivel}: se agregó con su dosis habitual.", "warning")
                nivel = ""
            filas = filas + [_fila_nueva(ejercicio, propios, nivel)]
        return filas
    verbo, _, posicion = accion.partition(":")
    indice = reglas._entero(posicion)
    if indice is None:
        return filas
    if verbo == "quitar":
        return reglas.quitar(filas, indice)
    if verbo in ("subir", "bajar"):
        return reglas.mover(filas, indice, verbo)
    return filas


def _pagina(id_capsula, valores, filas, errores, errores_filas, catalogo, niveles, status=200):
    duracion = reglas.duracion_estimada([reglas.fila_a_item(f) for f in filas], catalogo)
    por_categoria = {clave: [e for e in catalogo.values() if e.get("tipo") == clave] for clave, _ in CATEGORIAS_EJERCICIO}
    # Del catálogo solo lo que muestra el compositor; de los niveles, solo si cada ejercicio los tiene.
    visible = {i: {k: e.get(k) for k in ("id", "nombre", "unidad_dosis", "por_lado", "usa_tobillera")} for i, e in catalogo.items()}
    return pagina(
        "CapsulaForm", "Editar cápsula" if id_capsula else "Nueva cápsula", css=["css/paciente.css"], id_capsula=id_capsula, valores=valores, errores=errores, filas=filas,
        errores_filas=errores_filas + [{}] * (len(filas) - len(errores_filas)), catalogo=visible,
        niveles={i: True for i, propios in niveles.items() if propios},
        duracion_texto=reglas.duracion_texto(duracion), duracion_aproximada=bool(duracion.aproximada),
        opciones_objetivo=[{"valor": k, "etiqueta": v} for k, v in OBJETIVOS_CAPSULA],
        opciones_apoyo=[{"valor": "", "etiqueta": "Sin indicar"}] + [{"valor": k, "etiqueta": v} for k, v in APOYOS],
        grupos=[(etiqueta, [{"id": e["id"], "nombre": e["nombre"]} for e in sorted(por_categoria[clave], key=lambda e: e["nombre"])])
                for clave, etiqueta in CATEGORIAS_EJERCICIO if por_categoria[clave]],
        opciones_nivel={id_: [{"valor": "", "etiqueta": "Sin nivel"}]
                        + [{"valor": n, "etiqueta": f"Nivel {n}"} for n in NIVELES_OTAGO if n in propios]
                        for id_, propios in niveles.items()},
        niveles_otago=NIVELES_OTAGO, maximo=MAX_EJERCICIOS_CAPSULA), status


@bp.route("/capsulas/nueva", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def nueva():
    return _compositor(None)


@bp.route("/capsulas/<int:id_capsula>/editar", methods=["GET", "POST"])
@login_required
@roles_required("Kinesiologo")
def editar(id_capsula):
    _capsula_propia(id_capsula)
    return _compositor(id_capsula)


def _indices_de_filas():
    """Posiciones de fila distintas que llegaron en el formulario (``items-<n>-campo``)."""
    return {k.split("-")[1] for k in request.form if k.startswith("items-") and k.count("-") >= 2}


def _compositor(id_capsula):
    repo = get_repo()
    try:
        catalogo, niveles = _catalogo()
    except Exception:
        log.exception("Error al cargar la biblioteca para el compositor de capsulas")
        flash(MSG_CARGA_ERROR, "danger")
        return redirect(url_for("capsulas.listar"))

    if request.method == "GET":
        if id_capsula is None:
            return _pagina(None, {"nombre": "", "objetivo": "", "notas": ""}, [], {}, [], catalogo, niveles)
        capsula = repo.get_capsula(id_capsula)
        filas = [_fila_de_item(i) for i in repo.listar_items_de_capsula(id_capsula)]
        return _pagina(id_capsula, {"nombre": capsula["nombre"], "objetivo": capsula.get("objetivo") or "",
                                    "notas": capsula.get("notas") or ""}, filas, {}, [], catalogo, niveles)

    form = CapsulaForm(request.form)
    accion = request.form.get("accion") or "guardar"
    if accion == "guardar" and len(_indices_de_filas()) > MAX_EJERCICIOS_CAPSULA:
        # WTForms descartaria las filas de mas sin avisar: se guardaria una capsula distinta de la enviada.
        flash(f"Una cápsula admite hasta {MAX_EJERCICIOS_CAPSULA} ejercicios.", "danger")
        return _pagina(id_capsula, {"nombre": request.form.get("nombre", ""), "objetivo": request.form.get("objetivo", ""),
                                    "notas": request.form.get("notas", "")}, valores_items(form), {}, [], catalogo, niveles, status=400)
    valores = {"nombre": form.nombre.data or "", "objetivo": form.objetivo.data or "", "notas": form.notas.data or ""}
    filas = valores_items(form)
    if accion != "guardar":
        # Solo reordena o agrega en pantalla: no se valida ni se guarda nada todavia.
        return _pagina(id_capsula, valores, _aplicar_accion(accion, filas, catalogo, niveles), {}, [], catalogo, niveles)

    valido = form.validate()
    errores = forms.errores(form)
    errores_filas = errores_items(form)
    por_catalogo = reglas.errores_contra_catalogo(filas, catalogo, niveles)
    for i, mensajes in por_catalogo.items():
        errores_filas[i] = {**mensajes, **errores_filas[i]}      # el mensaje del formulario manda
    if not valido or por_catalogo:
        flash(MSG_REVISA, "danger")
        generales = {k: v for k, v in errores.items() if k != "items"}
        if "items" in errores and not filas:
            generales["secuencia"] = errores["items"]       # «agrega al menos un ejercicio»
        return _pagina(id_capsula, valores, filas, generales, errores_filas, catalogo, niveles, status=400)
    try:
        guardada = repo.guardar_capsula(id_capsula, current_user.id, form.datos())
    except Exception:
        log.exception("Error al guardar la capsula %s", id_capsula)
        flash(MSG_GUARDADO_ERROR, "danger")
        return _pagina(id_capsula, valores, filas, {}, [], catalogo, niveles, status=500)
    flash(f"Cápsula «{valores['nombre']}» guardada.", "success")
    if id_capsula:
        _avisar_a_quienes_la_usan(repo, id_capsula, [i["fk_id_ejercicio"] for i in form.datos()["items"]])
    destino = url_for("capsulas.listar")
    log.debug("capsula %s guardada", guardada)
    return redirect(destino)


def _avisar_a_quienes_la_usan(repo, id_capsula, ids_ejercicio):
    """Editar una capsula en uso cambia lo que sus pacientes ven en su proxima serie: se le dice al kinesiologo y, como en la
    asignacion (HU-11), se le avisa si algun ejercicio no es apto para la limitacion de alguno de ellos."""
    try:
        activas = repo.listar_asignaciones_activas_de_capsulas([id_capsula], formato.hoy().isoformat())
        pacientes = {a["fk_id_paciente"] for a in activas}
        if not pacientes:
            return
        flash(f"{len(pacientes)} paciente{'s' if len(pacientes) != 1 else ''} usa{'n' if len(pacientes) != 1 else ''} esta cápsula: "
              "verá" + ("n" if len(pacientes) != 1 else "") + " los cambios en su próxima serie.", "info")
        for id_paciente in sorted(pacientes):
            paciente = repo.get_paciente(id_paciente)
            aviso = _advertencias.para(paciente, ids_ejercicio)
            if aviso:
                flash(f"{paciente.get('nombre_completo')}: {aviso}", "warning")
    except Exception:
        log.exception("No se pudo avisar a los pacientes que usan la capsula %s", id_capsula)


# ------------------------------------------------------ duplicar y eliminar
@bp.route("/capsulas/<int:id_capsula>/duplicar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def duplicar(id_capsula):
    capsula = _capsula_propia(id_capsula)
    try:
        copia = get_repo().duplicar_capsula(id_capsula, current_user.id)
    except Exception:
        log.exception("Error al duplicar la capsula %s", id_capsula)
        flash(MSG_GUARDADO_ERROR, "danger")
        return redirect(url_for("capsulas.listar"))
    flash(f"Se creó una copia de «{capsula['nombre']}». Edítala sin afectar la original.", "success")
    return redirect(url_for("capsulas.editar", id_capsula=copia))


@bp.route("/capsulas/<int:id_capsula>/eliminar", methods=["POST"])
@login_required
@roles_required("Kinesiologo")
def eliminar(id_capsula):
    capsula = _capsula_propia(id_capsula)
    repo = get_repo()
    try:
        resultado = asignaciones.eliminar_capsula(repo, id_capsula, formato.hoy(), datetime.now(timezone.utc))
    except Exception:
        log.exception("Error al eliminar la capsula %s", id_capsula)
        flash(MSG_GUARDADO_ERROR, "danger")
    else:
        aviso = ""
        if resultado["pacientes"]:
            n = resultado["pacientes"]
            aviso = f" {n} paciente{'s' if n != 1 else ''} dejó de verla; sus resultados anteriores se conservan."
        flash(f"Cápsula «{capsula['nombre']}» eliminada.{aviso}", "success")
    return redirect(url_for("capsulas.listar"))
