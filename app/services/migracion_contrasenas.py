"""Migracion de contrasenas heredadas del prototipo (HU-29): quien guardaba la clave en texto plano pasa a un valor derivado.

Reglas puras sobre un repositorio inyectable; el comando ``flask migrar-contrasenas`` (app/cli.py) solo las invoca. Nunca se
devuelve ni se registra una contrasena: solo contadores y nombres de usuario.
"""

import secrets

from app.auth import hash_password, is_hashed


def pendientes(repo):
    """Usuarios cuya contrasena no es un valor derivado (texto plano o vacia)."""
    return [u for u in repo.listar_todos_los_usuarios() if not is_hashed(u.get("password"))]


def migrar(repo, simular=False):
    """Deriva la clave de cada cuenta pendiente y la obliga a cambiarla en el proximo ingreso.

    Devuelve ``{"migradas": [username...], "sin_clave": [username...]}``. Una cuenta sin clave (vacia) no puede ingresar
    con nada: queda con una clave aleatoria imposible de adivinar y marcada para que el administrador le asigne una.
    """
    resultado = {"migradas": [], "sin_clave": []}
    for usuario in pendientes(repo):
        clave = usuario.get("password") or ""
        if not simular:
            if clave:
                repo.actualizar_password(usuario["id"], hash_password(clave), debe_cambiar=True)
            else:
                repo.actualizar_password(usuario["id"], hash_password(secrets.token_urlsafe(32)), debe_cambiar=True)
        (resultado["migradas"] if clave else resultado["sin_clave"]).append(usuario["username"])
    return resultado
