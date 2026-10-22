"""Paginacion de consultas por rango (sin Flask ni base de datos).

Un solo lugar para la cuenta de paginas y para volver a la ultima cuando se pide una que ya no existe,
que usan la auditoria y el historial de sesiones."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Pagina:
    filas: list
    total: int
    pagina: int
    paginas_total: int


def paginar(consultar, pagina, por_pagina):
    """Pide la pagina ``pagina`` (desde 1) con ``consultar(offset, limite) -> (filas, total)``.

    El total no se conoce sin consultar: si la pagina pedida quedo fuera de rango se vuelve a pedir
    la ultima."""
    pagina = max(1, pagina)
    filas, total = consultar((pagina - 1) * por_pagina, por_pagina)
    paginas_total = max(1, math.ceil(total / por_pagina))
    if pagina > paginas_total:
        pagina = paginas_total
        filas, total = consultar((pagina - 1) * por_pagina, por_pagina)
    return Pagina(filas, total, pagina, paginas_total)
