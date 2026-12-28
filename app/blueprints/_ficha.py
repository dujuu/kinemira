"""Piezas compartidas por pacientes, sesiones y rutinas (la ficha del paciente)."""

import hashlib
import json
import logging
from datetime import datetime, timezone

from flask import abort, flash, url_for
from flask_login import current_user

from app.auditoria import marcar_paciente
from app.auth import puede_acceder_rutina, puede_acceder_sesion
from app.pagina import pagina as _pantalla
from app.constants import EVALUACIONES, GENEROS, MSG_CARGA_ERROR, OBJETIVOS_CAPSULA, OBJETIVOS_RUTINA
from app.repositories import get_repo
from app.services import (acceso_paciente, adherencia, almacen_video, asignaciones, evolucion, grabaciones, panel, perfil_sensorial,
                          progresion)
from app.services.historial import pagina_de_historial
from app.settings import get_settings
from app.utils import formato
from app.utils.formato import numero_texto

log = logging.getLogger(__name__)

PACIENTE_VACIO = {"nombrePaciente": "", "fechaNacimiento": "", "genero": "", "fkIdLimitacion": "", "peso": "",
                  "estatura": "", "vision": "normal", "audicion": "normal", "autorizaVideo": False}


def opciones_video():
    """Lo que el formulario necesita saber del video: a los cuántos días se borra (el texto de la casilla no puede mentir)."""
    return {"video_dias": get_settings().grabaciones_dias}


def opciones_sentidos():
    """Opciones de visión y audición para el formulario del paciente (perfil sensorial)."""
    return {"visiones": opciones(perfil_sensorial.OPCIONES_VISION), "audiciones": opciones(perfil_sensorial.OPCIONES_AUDICION)}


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
    """Valores del formulario de la ficha, con su ``version``: la huella de lo que se esta mostrando (ver ``pacientes.editar``)."""
    valores = _campos_de_paciente(paciente)
    return {**valores, "version": hashlib.sha256(json.dumps(valores, sort_keys=True).encode()).hexdigest()[:16]}


def _campos_de_paciente(paciente):
    return {"nombrePaciente": paciente.get("nombre_completo") or "",
            "fechaNacimiento": str(paciente.get("fecha_nacimiento") or "")[:10],
            "genero": (paciente.get("genero") or "").lower(),
            "fkIdLimitacion": str(paciente.get("fk_id_limitacion") or ""),
            "peso": numero_texto(paciente.get("peso")), "estatura": numero_texto(paciente.get("estatura")),
            "vision": perfil_sensorial.nivel(paciente.get("vision")), "audicion": perfil_sensorial.nivel(paciente.get("audicion")),
            "autorizaVideo": bool(paciente.get("autoriza_video"))}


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
    return (_advertencias.para(paciente, [i["fk_id_ejercicio"] for i in repo.listar_items_de_capsula(vigente["fk_id_capsula"])])
            or _advertencias.sin_revisar(paciente))


def _avisos_sensoriales(repo, paciente, vigente):
    """Avisos sobre el perfil sensorial de la persona y su plan vigente (lista de textos). Informan; no bloquean."""
    try:
        tipos = ()
        if vigente:
            catalogo = {e["id"]: e for e in repo.listar_ejercicios()}
            tipos = tuple((catalogo.get(i["fk_id_ejercicio"]) or {}).get("tipo") for i in repo.listar_items_de_capsula(vigente["fk_id_capsula"]))
        return perfil_sensorial.advertencias(paciente, tipos)
    except Exception:
        log.exception("No se pudieron revisar los avisos sensoriales del paciente %s", (paciente or {}).get("id_paciente"))
        return []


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
    registros = repo.listar_registros_para_evolucion(id_paciente)
    return {**evolucion.por_ejercicio(registros), "rendimiento": panel.resumen(registros, hoy),
            "sugerencias": progresion.sugerencias(registros), "nota_sugerencias": progresion.NOTA,
            "observaciones": repo.listar_observaciones_de(id_paciente), "vigente": vigente,
            "adherencia": adherencia.de_paciente(repo, id_paciente, hoy, get_settings().adherencia_dias_sin_actividad),
            "con_estado": asignaciones.estado(vigente, hoy) if vigente else None}


def _acceso_de(repo, id_paciente):
    """Estado del acceso de la persona mayor para el kinesiologo (nunca el codigo: solo se guarda su huella)."""
    ultimo = repo.ultimo_acceso_de(id_paciente)
    ahora = datetime.now(timezone.utc)
    return {"estado": acceso_paciente.estado(ultimo, ahora), "expira_en": (ultimo or {}).get("expira_en"),
            "ultimo_uso": (ultimo or {}).get("ultimo_uso")}


_TITULO_PESTANA = {"sesiones": "Sesiones", "rutinas": "Rutinas", "programa": "Programa", "historial": "Historial", "evolucion": "Evolución"}


# --- Lo que sale al navegador: solo los campos que la pantalla muestra (las filas de la base traen más de lo necesario). ---
def _paciente_visible(p):
    visible = {k: p.get(k) for k in ("id_paciente", "nombre_completo", "fecha_nacimiento", "genero", "fk_id_limitacion", "peso", "estatura",
                                     "guia_por_voz", "autoriza_video_en")}
    return {**visible, "vision": perfil_sensorial.nivel(p.get("vision")), "audicion": perfil_sensorial.nivel(p.get("audicion")),
            "autoriza_video": bool(p.get("autoriza_video"))}


def _sesion_visible(s):
    return {k: s.get(k) for k in ("id", "fecha", "objetivo", "evaluacion", "comentarios")}


def _rutina_visible(r):
    return {k: r.get(k) for k in ("id", "titulo", "objetivo", "duracion", "notas")}


def _anulacion_visible(fila):
    """Quien, cuando y por que se anulo una observacion o una evaluacion; None si sigue vigente. El nombre solo se sabe si fue la misma
    cuenta: un kinesiologo no puede leer los datos de otras cuentas."""
    if not fila.get("anulada_en"):
        return None
    propia = str(fila.get("anulada_por")) == str(current_user.id)
    return {"fecha": fila["anulada_en"], "motivo": fila.get("motivo_anulacion") or "",
            "quien": current_user.nombre_completo if propia else "otro profesional"}


def _historial_visible(h):
    if h is None:
        return None
    return {"total": h.total, "pagina": h.pagina, "paginas_total": h.paginas_total,
            "filas": [{k: f.get(k) for k in ("id", "fecha", "ejercicio", "categoria", "repeticiones", "duracion", "alertas", "motivo", "lugar", "video")}
                      | {"anulada": _anulacion_visible(f)} for f in h.filas]}


def _asignacion_visible(a):
    capsula = a.get("Capsulas")
    return {"id": a.get("id"), "fecha_inicio": a.get("fecha_inicio"), "fecha_termino": a.get("fecha_termino"),
            "frecuencia_semanal": a.get("frecuencia_semanal"), "estado": a.get("estado"),
            "Capsulas": {"nombre": capsula.get("nombre"), "objetivo": capsula.get("objetivo")} if capsula else None}


def _programa_visible(programa):
    if programa is None:
        return None
    return {"vigente": _asignacion_visible(programa["vigente"]) if programa["vigente"] else None,
            "otras": [_asignacion_visible(a) for a in programa["otras"]], "capsulas": programa["capsulas"],
            "estados": programa["estados"], "acceso": programa["acceso"], "advertencia": programa.get("advertencia", ""),
            "avisos_sensoriales": programa.get("avisos_sensoriales", [])}


def _seguimiento_visible(seg):
    if seg is None:
        return None
    return {"series": seg.get("series", []), "declaradas": seg.get("declaradas", []), "rendimiento": seg["rendimiento"],
            "sugerencias": seg["sugerencias"], "nota_sugerencias": seg["nota_sugerencias"],
            "observaciones": [{"id": o.get("id"), "fecha": o.get("fecha"), "texto": o.get("texto"), "anulada": _anulacion_visible(o)}
                              for o in seg["observaciones"]],
            "vigente": _asignacion_visible(seg["vigente"]) if seg["vigente"] else None, "adherencia": seg["adherencia"]}


def _liberar_videos_vencidos(repo, ahora):
    """Al listar el historial se borra lo vencido (a lo más una vez por hora); nunca falla ni demora la pantalla más de lo debido."""
    try:
        grabaciones.purgar_si_toca(repo, almacen_video.get_almacen(), ahora)
    except Exception:
        log.exception("No se pudo liberar el espacio de los videos vencidos")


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
            ahora = datetime.now(timezone.utc)
            historial = pagina_de_historial(repo, paciente["id_paciente"], pagina, ahora=ahora)
            _liberar_videos_vencidos(repo, ahora)
        if pestana == "programa" and not edicion:
            programa = _programa_de(repo, paciente["id_paciente"])
            programa["advertencia"] = _advertencia_del_plan(repo, paciente, programa["vigente"])
            programa["avisos_sensoriales"] = _avisos_sensoriales(repo, paciente, programa["vigente"])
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
    return _pantalla(
        "FichaPaciente", f"{paciente.get('nombre_completo') or 'Paciente'}: {_TITULO_PESTANA.get(pestana, 'Datos')}", css=["css/paciente.css"],
        paciente=_paciente_visible(paciente),
        pestana="datos" if edicion else pestana, edicion=edicion, sesiones=[_sesion_visible(s) for s in sesiones],
        rutinas=[_rutina_visible(r) for r in rutinas], ejercicios_por_rutina=ejercicios_por_rutina,
        historial=_historial_visible(historial), urls_historial=urls_historial, programa=_programa_visible(programa),
        seguimiento=_seguimiento_visible(seguimiento),
        val_observacion=val_observacion if val_observacion is not None else {"texto": ""}, err_observacion=err_observacion or {},
        val_asignacion=val_asignacion if val_asignacion is not None else programa_valores_vacios(),
        err_asignacion=err_asignacion or {}, acceso_nuevo=acceso_nuevo,
        error_carga=error_carga, hoy=hoy, generos=opciones(GENEROS), evaluaciones=opciones_evaluacion(),
        limitaciones=opciones_limitaciones(),
        limitacion_texto={o["valor"]: o["etiqueta"] for o in opciones_limitaciones()},
        objetivos_rutina=opciones(OBJETIVOS_RUTINA), objetivo_texto=dict(OBJETIVOS_RUTINA),
        objetivo_capsula_texto=dict(OBJETIVOS_CAPSULA),
        genero_texto=dict(GENEROS), vision_texto=perfil_sensorial.TEXTO_VISION, audicion_texto=perfil_sensorial.TEXTO_AUDICION,
        **opciones_sentidos(), **opciones_video(),
        val_paciente=val_paciente if val_paciente is not None else valores_de_paciente(paciente),
        err_paciente=err_paciente or {},
        val_sesion=val_sesion if val_sesion is not None else
        {"fecha": hoy, "objetivo": "", "evaluacion": "", "comentarios": ""},
        err_sesion=err_sesion or {},
        val_rutina=val_rutina if val_rutina is not None else
        {"tituloRutina": "", "objetivoRutina": "", "tiempoRutina": "", "notasRutina": ""},
        err_rutina=err_rutina or {},
    ), status
