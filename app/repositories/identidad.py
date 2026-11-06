"""Identidad por peticion (HU-30): el servidor firma un JWT corto con quien hace la peticion y consulta la base con el.

PostgREST valida la firma, cambia al rol ``authenticated`` y deja los claims disponibles para las politicas de fila de
supabase/migrations/20261025110000_rls_por_rol.sql. Asi la base aplica sus propias reglas aunque una ruta de la aplicacion
olvidara un permiso. La clave de servicio (que omite esas reglas) queda solo para lo que ocurre antes de saber quien es,
la auditoria y los datos que el servidor guarda tras verificar un token firmado (``Repositorio.como_servicio()``).

Sin identidad la consulta va como ``anon``, que no tiene ningun permiso: negar es lo que ocurre por omision.
"""

import threading
import time
from dataclasses import dataclass

import httpx
import jwt
from postgrest import SyncPostgrestClient

TTL_SEGUNDOS = 120          # alcanza para una peticion; el token no se guarda ni se entrega al navegador
ALGORITMO = "HS256"

_http = None
_candado = threading.Lock()


@dataclass(frozen=True)
class Identidad:
    usuario_id: int
    rol: str
    paciente_id: int | None = None      # solo la cuenta de la persona mayor


def emitir_jwt(identidad, secreto, ahora=None, ttl=TTL_SEGUNDOS):
    """JWT firmado con los claims que leen las politicas (uid, rol, pid) y los que exige PostgREST (role, exp)."""
    ahora = int(time.time() if ahora is None else ahora)
    claims = {
        "iss": "kinemira", "aud": "authenticated", "role": "authenticated", "sub": str(identidad.usuario_id),
        "uid": identidad.usuario_id, "rol": identidad.rol, "pid": identidad.paciente_id,
        "iat": ahora, "exp": ahora + ttl,
    }
    return jwt.encode(claims, secreto, algorithm=ALGORITMO)


def _conexiones():
    """Un solo grupo de conexiones compartido por todos los clientes por peticion (httpx.Client es seguro entre hilos)."""
    global _http
    with _candado:
        if _http is None:
            _http = httpx.Client(timeout=httpx.Timeout(15.0), follow_redirects=True, http2=True)
        return _http


def _cliente(url, apikey, token=None):
    cabeceras = {"apikey": apikey, "Accept": "application/json", "Content-Type": "application/json"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    return SyncPostgrestClient(f"{url.rstrip('/')}/rest/v1", headers=cabeceras, http_client=_conexiones())


def cliente_para(identidad, ajustes):
    """Cliente de PostgREST que consulta como ``identidad``; sin identidad, como ``anon`` (sin permisos)."""
    token = emitir_jwt(identidad, ajustes.supabase_jwt_secret.get_secret_value()) if identidad else None
    return _cliente(ajustes.supabase_url, ajustes.supabase_anon_key.get_secret_value(), token)


def identidad_actual():
    """Identidad del usuario con sesion en la peticion en curso; None si no hay peticion o sesion."""
    from flask import has_request_context
    if not has_request_context():
        return None
    from flask_login import current_user
    if not getattr(current_user, "is_authenticated", False):
        return None
    return Identidad(int(current_user.id), current_user.rol, getattr(current_user, "fk_id_paciente", None))


def cliente_de_la_peticion():
    """Cliente de la peticion en curso (uno por identidad y por peticion)."""
    from flask import g, has_request_context
    from app.settings import get_settings
    identidad = identidad_actual()
    if not has_request_context():
        return cliente_para(identidad, get_settings())
    guardado = getattr(g, "_kmr_cliente", None)
    if guardado is None or guardado[0] != identidad:
        guardado = (identidad, cliente_para(identidad, get_settings()))
        g._kmr_cliente = guardado
    return guardado[1]
