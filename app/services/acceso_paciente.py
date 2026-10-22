"""Codigo de acceso de la persona mayor (sin Flask ni base de datos).

DISEÑO. La persona mayor no recuerda un usuario y una contraseña: entra con un codigo personal que el
kinesiologo le entrega (escrito o como enlace). Sin segundo factor para este rol (RFN-2: solo ve su propia
informacion). Para que sea simple sin ser debil:

* 10 caracteres de un alfabeto de 31 sin letras ambiguas (I, L, O, 0, 1): ~49,5 bits de entropia, azar del
  sistema (``secrets``), no derivado de datos del paciente;
* en la base solo se guarda su HUELLA: HMAC-SHA256 con una clave derivada del secreto del servidor, asi un
  volcado de la base no permite calcular los codigos fuera de linea;
* caduca (180 dias), se revoca y se regenera; hay uno activo por paciente;
* el limite de intentos por IP y el mensaje unico de error estan en la ruta de ingreso.
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

ALFABETO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"          # 31 simbolos
LARGO = 10
VIGENCIA = timedelta(days=180)
_CONTEXTO = b"kinemira/acceso-paciente/v1"


def generar_codigo():
    """Codigo nuevo en su forma canonica (sin guion)."""
    return "".join(secrets.choice(ALFABETO) for _ in range(LARGO))


def con_guion(codigo):
    """``K7M49-PQX2A``: dos grupos de 5, mas faciles de leer y de copiar."""
    return f"{codigo[:LARGO // 2]}-{codigo[LARGO // 2:]}"


def normalizar(texto):
    """Forma canonica de lo que escribio la persona (mayusculas, sin espacios ni guiones) o None si no puede ser
    un codigo (largo o caracteres fuera del alfabeto)."""
    limpio = "".join(c for c in str(texto or "").upper() if c.isalnum())
    if len(limpio) != LARGO or any(c not in ALFABETO for c in limpio):
        return None
    return limpio


def huella(codigo, secreto):
    """HMAC-SHA256 (hex, 64 caracteres) del codigo canonico con una clave derivada de ``secreto``."""
    clave = hmac.new(str(secreto).encode(), _CONTEXTO, hashlib.sha256).digest()
    return hmac.new(clave, codigo.encode(), hashlib.sha256).hexdigest()


def esta_vigente(acceso, ahora):
    """Un acceso sirve si no fue revocado y no ha caducado (``ahora`` con zona horaria)."""
    from app.utils.formato import a_datetime_local
    if not acceso or acceso.get("revocado_en"):
        return False
    expira = a_datetime_local(acceso.get("expira_en"))
    return expira is not None and ahora < expira


def estado(acceso, ahora):
    """``sin_acceso`` | ``activo`` | ``caducado`` | ``revocado`` para mostrarselo al kinesiologo."""
    if not acceso:
        return "sin_acceso"
    if acceso.get("revocado_en"):
        return "revocado"
    return "activo" if esta_vigente(acceso, ahora) else "caducado"


def nombre_de_usuario(id_paciente):
    """Usuario interno de la cuenta de la persona mayor (nadie lo escribe nunca)."""
    return f"paciente-{id_paciente}"
