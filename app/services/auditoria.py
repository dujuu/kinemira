"""Consulta de la auditoria: parametros validados y paginacion (sin Flask)."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.auditoria import RESULTADOS
from app.services.paginacion import paginar
from app.utils.formato import ZONA

POR_PAGINA_AUDITORIA = 25
MAX_ENTERO = 2_147_483_647                 # mas alla no hay ningun id ni pagina real y la base respondia con un error
FECHA_MIN, FECHA_MAX = date(2000, 1, 1), date(2100, 12, 31)


def _entero(valor):
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        return None
    return n if 0 < n <= MAX_ENTERO else None


def _fecha(valor):
    try:
        fecha = datetime.strptime(str(valor).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return fecha if FECHA_MIN <= fecha <= FECHA_MAX else None


@dataclass(frozen=True)
class ParametrosAuditoria:
    usuario: int | None = None
    paciente: int | None = None
    resultado: str = ""
    desde: object = None   # date | None
    hasta: object = None   # date | None (inclusive)
    pagina: int = 1

    @classmethod
    def desde_args(cls, args):
        """Normaliza ``request.args``: lo desconocido o invalido se descarta."""
        resultado = (args.get("resultado") or "").strip().lower()
        return cls(
            usuario=_entero(args.get("usuario")),
            paciente=_entero(args.get("paciente")),
            resultado=resultado if resultado in RESULTADOS else "",
            desde=_fecha(args.get("desde")),
            hasta=_fecha(args.get("hasta")),
            pagina=_entero(args.get("pagina")) or 1,
        )

    @property
    def hay_filtros(self):
        return any((self.usuario, self.paciente, self.resultado, self.desde, self.hasta))


def listar(repo, p, por_pagina=POR_PAGINA_AUDITORIA):
    """Eventos de ``p`` del mas reciente al mas antiguo, en la zona horaria de Chile."""
    desde = datetime.combine(p.desde, time.min, ZONA) if p.desde else None
    hasta = datetime.combine(p.hasta + timedelta(days=1), time.min, ZONA) if p.hasta else None

    def consultar(offset, limite):
        return repo.listar_auditoria(
            usuario_id=p.usuario, paciente_id=p.paciente, resultado=p.resultado or None,
            desde=desde, hasta_exclusivo=hasta, offset=offset, limite=limite)

    return paginar(consultar, p.pagina, por_pagina)
