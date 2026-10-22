"""Consulta de la auditoria: parametros validados y paginacion (sin Flask)."""

import math
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from app.auditoria import RESULTADOS
from app.utils.formato import ZONA

POR_PAGINA_AUDITORIA = 25


def _entero(valor):
    try:
        n = int(str(valor).strip())
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _fecha(valor):
    try:
        return datetime.strptime(str(valor).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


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


@dataclass(frozen=True)
class PaginaAuditoria:
    eventos: list
    total: int
    pagina: int
    paginas_total: int


def listar(repo, p, por_pagina=POR_PAGINA_AUDITORIA):
    """Eventos de ``p`` del mas reciente al mas antiguo, en la zona horaria de Chile."""
    desde = datetime.combine(p.desde, time.min, ZONA) if p.desde else None
    hasta = datetime.combine(p.hasta + timedelta(days=1), time.min, ZONA) if p.hasta else None
    # El total no se conoce sin consultar: se pide la pagina pedida y, si quedo
    # fuera de rango, se vuelve a pedir la ultima.
    filas, total = repo.listar_auditoria(
        usuario_id=p.usuario, paciente_id=p.paciente, resultado=p.resultado or None,
        desde=desde, hasta_exclusivo=hasta, offset=(p.pagina - 1) * por_pagina, limite=por_pagina)
    paginas_total = max(1, math.ceil(total / por_pagina))
    pagina = min(p.pagina, paginas_total)
    if pagina != p.pagina:
        filas, total = repo.listar_auditoria(
            usuario_id=p.usuario, paciente_id=p.paciente, resultado=p.resultado or None,
            desde=desde, hasta_exclusivo=hasta, offset=(pagina - 1) * por_pagina, limite=por_pagina)
    return PaginaAuditoria(filas, total, pagina, paginas_total)
