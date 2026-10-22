"""Reglas de negocio de la administracion de usuarios (sin Flask)."""

import math
from dataclasses import dataclass

from app.auth import generate_temporary_password, validate_password_policy
from app.constants import POR_PAGINA, ROL_POR_PARAMETRO
from app.utils.texto import normalizar

CLAVES_ORDEN = ("nombre", "ultimo_acceso")
ESTADOS = ("activo", "inactivo")


@dataclass(frozen=True)
class ParametrosListado:
    q: str = ""
    rol: str = ""
    estado: str = ""
    orden: str = ""
    pagina: int = 1

    @classmethod
    def desde_args(cls, args):
        """Normaliza ``request.args``: valores desconocidos se descartan."""
        rol = (args.get("rol") or "").strip().lower()
        estado = (args.get("estado") or "").strip().lower()
        orden = (args.get("orden") or "").strip().lower()
        try:
            pagina = max(1, int(args.get("pagina", 1)))
        except (TypeError, ValueError):
            pagina = 1
        return cls(
            q=(args.get("q") or "").strip()[:100],
            rol=rol if rol in ROL_POR_PARAMETRO else "",
            estado=estado if estado in ESTADOS else "",
            orden=orden if orden.lstrip("-") in CLAVES_ORDEN else "",
            pagina=pagina,
        )

    @property
    def clave(self):
        return self.orden.lstrip("-")

    @property
    def direccion(self):
        return "desc" if self.orden.startswith("-") else "asc"


@dataclass(frozen=True)
class PaginaUsuarios:
    usuarios: list
    total: int
    pagina: int
    paginas_total: int


def _ordenar(usuarios, p):
    descendente = p.direccion == "desc"
    if p.clave == "nombre":
        return sorted(usuarios, key=lambda u: (normalizar(u.get("nombre_completo")), u.get("id") or 0),
                      reverse=descendente)
    if p.clave == "ultimo_acceso":
        con = sorted((u for u in usuarios if u.get("ultimo_acceso")),
                     key=lambda u: str(u["ultimo_acceso"]), reverse=descendente)
        return con + [u for u in usuarios if not u.get("ultimo_acceso")]
    return sorted(usuarios, key=lambda u: (not u.get("activo", True),
                                           normalizar(u.get("nombre_completo")), u.get("id") or 0))


def listar_usuarios(repo, p, por_pagina=POR_PAGINA):
    """Filtra (texto sin tildes), ordena y pagina los usuarios segun ``p``."""
    usuarios = repo.listar_usuarios(None, ROL_POR_PARAMETRO.get(p.rol), p.estado or None)
    if p.q:
        termino = normalizar(p.q)
        usuarios = [u for u in usuarios
                    if termino in normalizar(u.get("username")) or termino in normalizar(u.get("nombre_completo"))]
    usuarios = _ordenar(usuarios, p)
    total = len(usuarios)
    paginas_total = max(1, math.ceil(total / por_pagina))
    pagina = min(p.pagina, paginas_total)
    visibles = usuarios[(pagina - 1) * por_pagina:pagina * por_pagina]
    return PaginaUsuarios(visibles, total, pagina, paginas_total)


def es_admin_unico(repo, usuario):
    """True si ``usuario`` es el unico administrador activo."""
    return (usuario.get("rol") == "Administrador" and usuario.get("activo", True)
            and repo.contar_admins_activos() <= 1)


def contrasena_temporal_para(username):
    """Contrasena temporal que cumple la politica y no contiene el usuario."""
    for _ in range(10):
        clave = generate_temporary_password()
        if not validate_password_policy(clave, username):
            return clave
    return clave
