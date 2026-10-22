"""Piezas compartidas por pacientes, sesiones y rutinas (la ficha del paciente)."""

import logging
from datetime import datetime, timezone

from flask import abort, flash, render_template, url_for
from flask_login import current_user

from app.auditoria import marcar_paciente
from app.auth import puede_acceder_rutina, puede_acceder_sesion
from app.constants import EVALUACIONES, GENEROS, MSG_CARGA_ERROR, OBJETIVOS_CAPSULA, OBJETIVOS_RUTINA
from app.repositories import get_repo
from app.services import acceso_paciente, adherencia, asignaciones, evolucion
from app.services.historial import pagina_de_historial
from app.settings import get_settings
from app.utils import formato
from app.utils.formato import numero_texto

log = logging.getLogger(__name__)

PACIENTE_VACIO = {"nombrePaciente": "", "fechaNacimiento": "", "genero": "", "fkIdLimitacion": "", "peso": "",
                  "estatura": ""}


def opciones(pares):
    return [{"valor": v, "etiqueta": e} for v, e in pares]


def opciones_limitaciones():
    """Catalogo vigente de limitaciones fisicas como opciones de un select."""
    return [{"valor": str(lim["id"]), "etiqueta": lim["nombre"]} for lim in get_repo().listar_limitaciones()]


def opciones_evaluacion():
    return opciones([(e, e) for e in EVALUACIONES])


def url_ficha(id_paciente, pestana="datos", pagina=1):
    if pestana == "datos":
        return url_for("pacientes.ficha", id_paciente=id_paciente)
    extra = {"pagina": pagina} if pagina and pagina > 1 else {}
    return url_for("pacientes.ficha", id_paciente=id_paciente, pestana=pestana, **extra)


def sesion_autorizada(id_sesion):
    sesion = get_repo().get_sesion(id_sesion)
    if sesion is None:
        abort(404)
    marcar_paciente(sesion.get("fk_id_paciente"))
    if not puede_acceder_sesion(id_sesion):
        abort(403)
    return sesion


def rutina_autorizada(id_rutina):
    rutina = get_repo().get_rutina(id_rutina)
    if rutina is None:
        abort(404)
    marcar_paciente(rutina.get("fk_id_paciente"))
    if not puede_acceder_rutina(id_rutina):
        abort(403)
    return rutina


def valores_de_paciente(paciente):
    return {"nombrePaciente": paciente.get("nombre_completo") or "",
            "fechaNacimiento": str(paciente.get("fecha_nacimiento") or "")[:10],
            "genero": (paciente.get("genero") or "").lower(),
            "fkIdLimitacion": str(paciente.get("fk_id_limitacion") or ""),
            "peso": numero_texto(paciente.get("peso")), "estatura": numero_texto(paciente.get("estatura"))}


def valores_de_rutina(rutina):
    return {"tituloRutina": rutina.get("titulo") or "", "objetivoRutina": rutina.get("objetivo") or "",
            "tiempoRutina": str(rutina.get("duracion") or ""), "notasRutina": rutina.get("notas") or ""}


def valores_de_sesion(sesion):
    return {"fecha": str(sesion.get("fecha") or "")[:10], "objetivo": sesion.get("objetivo") or "",
            "evaluacion": sesion.get("evaluacion") or "", "comentarios": sesion.get("comentarios") or ""}


def programa_valores_vacios():
    from app.blueprints.programa import valores_vacios
    return valores_vacios()


def _advertencia_del_plan(repo, paciente, vigente):
    """HU-11: ejercicios de la capsula vigente que figuran como no aptos para la limitacion del paciente (texto, o vacio)."""
    if not vigente:
        return ""
    from app.blueprints import _advertencias
    return _advertencias.para(paciente, [i["fk_id_ejercicio"] for i in repo.listar_items_de_capsula(vigente["fk_id_capsula"])])


def _programa_de(repo, id_paciente):
    """Lo que muestra la pestaña Programa: la capsula vigente, el resto del historial y las capsulas asignables."""
    hoy = formato.hoy()
    todas = repo.listar_asignaciones_de(id_paciente)
    con_estado = [{**a, "estado": asignaciones.estado(a, hoy)} for a in todas]
    return {"vigente": next((a for a in con_estado if a["estado"] == "vigente"), None),
            "otras": [a for a in con_estado if a["estado"] != "vigente"],
            "capsulas": [{"valor": str(c["id"]), "etiqueta": c["nombre"]} for c in repo.listar_capsulas_de(current_user.id)],
            "estados": asignaciones.ESTADOS, "acceso": _acceso_de(repo, id_paciente)}


def _evolucion_de(repo, id_paciente):
    """Lo que muestra la pestaña Evolución (HU-23, HU-25): series por ejercicio, observaciones y el plan vigente."""
    hoy = formato.hoy()
    vigente = repo.get_asignacion_vigente(id_paciente, hoy.isoformat())
    return {**evolucion.por_ejercicio(repo.listar_registros_para_evolucion(id_paciente)),
            "observaciones": repo.listar_observaciones_de(id_paciente), "vigente": vigente,
            "adherencia": adherencia.de_paciente(repo, id_paciente, hoy, get_settings().adherencia_dias_sin_actividad),
            "con_estado": asignaciones.estado(vigente, hoy) if vigente else None}


def _acceso_de(repo, id_paciente):
    """Estado del acceso de la persona mayor para el kinesiologo (nunca el codigo: solo se guarda su huella)."""
    ultimo = repo.ultimo_acceso_de(id_paciente)
    ahora = datetime.now(timezone.utc)
    return {"estado": acceso_paciente.estado(ultimo, ahora), "expira_en": (ultimo or {}).get("expira_en"),
            "ultimo_uso": (ultimo or {}).get("ultimo_uso")}


def render_ficha(paciente, pestana="datos", edicion=False, status=200, val_paciente=None, err_paciente=None,
                 val_sesion=None, err_sesion=None, val_rutina=None, err_rutina=None, pagina=1,
                 val_asignacion=None, err_asignacion=None, acceso_nuevo=None, val_observacion=None, err_observacion=None):
    repo = get_repo()
    sesiones, rutinas, error_carga = [], [], False
    ejercicios_por_rutina = {}
    historial = None
    programa = None
    seguimiento = None
    try:
        sesiones = repo.listar_sesiones_de(paciente["id_paciente"])
        rutinas = repo.listar_rutinas_de(paciente["id_paciente"])
        ejercicios_por_rutina = repo.contar_ejercicios_por_rutina([r["id"] for r in rutinas])
        if pestana == "historial" and not edicion:
            historial = pagina_de_historial(repo, paciente["id_paciente"], pagina)
        if pestana == "programa" and not edicion:
            programa = _programa_de(repo, paciente["id_paciente"])
            programa["advertencia"] = _advertencia_del_plan(repo, paciente, programa["vigente"])
        if pestana == "evolucion" and not edicion:
            seguimiento = _evolucion_de(repo, paciente["id_paciente"])
    except Exception:
        log.exception("Error al cargar sesiones/rutinas del paciente %s", paciente.get("id_paciente"))
        flash(MSG_CARGA_ERROR, "danger")
        error_carga, status = True, 500
    sesiones = sorted(sesiones, key=lambda s: (str(s.get("fecha") or ""), s.get("id") or 0), reverse=True)
    hoy = formato.hoy().isoformat()
    urls_historial = {}
    if historial is not None:
        n, total = historial.pagina, historial.paginas_total
        id_p = paciente["id_paciente"]
        urls_historial = {
            "anterior": url_ficha(id_p, "historial", n - 1) if n > 1 else None,
            "siguiente": url_ficha(id_p, "historial", n + 1) if n < total else None,
        }
    return render_template(
        "views/kine/CRUDpacientes/fichaPaciente.html", paciente=paciente,
        pestana="datos" if edicion else pestana, edicion=edicion, sesiones=sesiones, rutinas=rutinas,
        ejercicios_por_rutina=ejercicios_por_rutina,
        historial=historial, urls_historial=urls_historial, programa=programa, seguimiento=seguimiento,
        val_observacion=val_observacion if val_observacion is not None else {"texto": ""}, err_observacion=err_observacion or {},
        val_asignacion=val_asignacion if val_asignacion is not None else programa_valores_vacios(),
        err_asignacion=err_asignacion or {}, acceso_nuevo=acceso_nuevo,
        error_carga=error_carga, hoy=hoy, generos=opciones(GENEROS), evaluaciones=opciones_evaluacion(),
        limitaciones=opciones_limitaciones(),
        limitacion_texto={o["valor"]: o["etiqueta"] for o in opciones_limitaciones()},
        objetivos_rutina=opciones(OBJETIVOS_RUTINA), objetivo_texto=dict(OBJETIVOS_RUTINA),
        objetivo_capsula_texto=dict(OBJETIVOS_CAPSULA),
        genero_texto=dict(GENEROS),
        val_paciente=val_paciente if val_paciente is not None else valores_de_paciente(paciente),
        err_paciente=err_paciente or {},
        val_sesion=val_sesion if val_sesion is not None else
        {"fecha": hoy, "objetivo": "", "evaluacion": "", "comentarios": ""},
        err_sesion=err_sesion or {},
        val_rutina=val_rutina if val_rutina is not None else
        {"tituloRutina": "", "objetivoRutina": "", "tiempoRutina": "", "notasRutina": ""},
        err_rutina=err_rutina or {},
    ), status
