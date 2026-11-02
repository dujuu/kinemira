"""Consulta de la auditoria de accesos (solo Administrador)."""

import logging
from dataclasses import replace

from flask import Blueprint, flash, request, url_for
from flask_login import login_required

from app import auditoria as nucleo
from app.auth import roles_required
from app.repositories import get_repo
from app.pagina import pagina
from app.services import auditoria as servicio
from app.services.auditoria import ParametrosAuditoria

log = logging.getLogger(__name__)
bp = Blueprint("auditoria", __name__, url_prefix="/auditoria")

_OPCIONES_RESULTADO = [{"valor": "", "etiqueta": "Todos"}] + [
    {"valor": k, "etiqueta": v} for k, v in nucleo.RESULTADOS.items()]


def _url(p, **cambios):
    p = replace(p, **cambios)
    valores = {"usuario": p.usuario, "paciente": p.paciente, "resultado": p.resultado,
               "desde": p.desde.isoformat() if p.desde else None,
               "hasta": p.hasta.isoformat() if p.hasta else None,
               "pagina": None if p.pagina == 1 else p.pagina}
    return url_for("auditoria.listar", **{k: v for k, v in valores.items() if v not in ("", None)})


def _parametros(p):
    """Los filtros vigentes tal como los usa la pantalla (fechas en ISO, y si hay alguno)."""
    return {"usuario": p.usuario, "paciente": p.paciente, "resultado": p.resultado,
            "desde": p.desde.isoformat() if p.desde else None, "hasta": p.hasta.isoformat() if p.hasta else None,
            "hay_filtros": p.hay_filtros}


def _fila(e):
    return {
        "ocurrido_en": e.get("ocurrido_en"),
        "usuario": e.get("username") or "—",
        "rol": e.get("rol"),
        "accion": nucleo.etiqueta(e.get("accion")),
        "metodo": e.get("metodo"),
        "paciente_id": e.get("paciente_id"),
        "resultado": e.get("resultado"),
        "resultado_texto": nucleo.RESULTADOS.get(e.get("resultado"), e.get("resultado")),
        "estado_http": e.get("estado_http"),
        "ip": e.get("ip") or "—",
    }


@bp.route("", methods=["GET"])
@login_required
@roles_required("Administrador")
def listar():
    p = ParametrosAuditoria.desde_args(request.args)
    repo = get_repo()
    try:
        resultado = servicio.listar(repo, p)
        usuarios = repo.listar_usuarios()
    except Exception:
        log.exception("Error al consultar la auditoria")
        flash("No pudimos cargar la auditoría. Intenta de nuevo.", "danger")
        return pagina("AuditoriaLista", "Auditoría", error_carga=True,
                      filas=[], total=0, p=_parametros(p), usuarios=[], pagina=1,
                      paginas_total=1, url_anterior=None, url_siguiente=None,
                      url_limpiar=url_for("auditoria.listar"),
                      opciones_resultado=_OPCIONES_RESULTADO), 500
    p = replace(p, pagina=resultado.pagina)
    n, total = resultado.pagina, resultado.paginas_total
    return pagina(
        "AuditoriaLista", "Auditoría", error_carga=False,
        filas=[_fila(e) for e in resultado.filas], total=resultado.total, p=_parametros(p),
        usuarios=[{"valor": str(u["id"]), "etiqueta": u.get("nombre_completo") or u.get("username")}
                  for u in usuarios],
        opciones_resultado=_OPCIONES_RESULTADO, url_limpiar=url_for("auditoria.listar"),
        pagina=n, paginas_total=total,
        url_anterior=_url(p, pagina=n - 1) if n > 1 else None,
        url_siguiente=_url(p, pagina=n + 1) if n < total else None,
    )
