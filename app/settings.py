"""Configuracion tipada y validada desde variables de entorno o .env.

pydantic-settings valida al arrancar: si falta una variable o la clave secreta
es demasiado corta, la app no inicia (falla temprano, con un mensaje claro) en
vez de arrancar mal configurada. Las variables de entorno tienen prioridad
sobre el archivo .env.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

RAIZ = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", extra="ignore")

    # Secretos
    flask_secret_key: SecretStr = Field(min_length=32)
    supabase_url: str
    supabase_service_role_key: SecretStr
    # HU-30: el servidor firma por peticion un JWT con la identidad de quien la hace (HS256 con el secreto JWT del proyecto:
    # `supabase status` -> JWT_SECRET) y consulta con la llave anon, que no da acceso a nada por si sola.
    supabase_anon_key: SecretStr
    supabase_jwt_secret: SecretStr = Field(min_length=32)

    # Servidor
    flask_debug: bool = False
    log_nivel: str = "INFO"
    # Direccion publica del sistema (p. ej. https://kinemira.cl). Con ella se arman los enlaces de acceso que se entregan a las
    # personas mayores; sin ella se usa la direccion de la peticion (valido en desarrollo, no en produccion: la cabecera Host
    # la manda quien hace la peticion).
    url_publica: str = ""
    app_host: str = "127.0.0.1"
    allowed_origins: Annotated[list[str], NoDecode] = []

    # Transporte seguro: activar al servir detras de HTTPS (proxy inverso).
    forzar_https: bool = False
    proxies_confiables: int = Field(default=0, ge=0, le=5)

    # Limite de peticiones
    ratelimit_storage_uri: str = "memory://"
    limite_por_defecto: str = "300 per minute"
    limite_login_ip: str = "5 per minute;30 per hour"
    limite_ingreso_ip: str = "10 per minute;60 per hour"      # codigo de la persona mayor (mas permisivo: se digita mal)
    limite_login_usuario: str = "20 per hour"
    limite_cambio_password: str = "10 per hour"
    limite_reporte: str = "20 per hour"                       # descargas del reporte de progreso (HU-26): son datos de salud
    # Canal de camara (HT-09): cuadros por segundo que acepta cada conexion (el navegador manda ~20) y tamano maximo de un
    # mensaje; un cuadro JPEG de 640x480 pesa ~35 KB.
    limite_cuadros: str = "60 per second"
    socket_max_bytes: int = Field(default=2 * 1024 * 1024, ge=64 * 1024, le=16 * 1024 * 1024)

    sesion_horas: int = Field(default=8, ge=1, le=72)

    # Adherencia (HU-24): dias seguidos sin guardar ninguna serie desde los que se marca al paciente como posible abandono.
    # PENDIENTE_VALIDAR: lo define el cliente (el kinesiologo), no el equipo; 7 es solo el valor de partida.
    adherencia_dias_sin_actividad: int = Field(default=7, ge=1, le=90)

    # Video de los ejercicios: solo se graba a quien el kinesiologo marco como «autoriza video». GRABACIONES_ACTIVAS=false apaga
    # todo de un golpe (no se emiten tickets ni se acepta lo que ya venia); el video se borra a los GRABACIONES_DIAS de creado
    # (cambiar GRABACIONES_DIAS solo afecta a los videos nuevos: eliminar_en queda fijo al grabar) y cada archivo pesa a lo mas
    # GRABACIONES_MAX_MB (el tope de Storage es 50 MiB: ver supabase/config.toml).
    grabaciones_activas: bool = True
    grabaciones_dias: int = Field(default=14, ge=1, le=365)
    grabaciones_max_mb: int = Field(default=30, ge=1, le=50)

    # Costo de scrypt para las contrasenas (HU-29). Por defecto el minimo que recomienda OWASP (N=2^17, r=8, p=1: 128 MiB y
    # ~0,3 s por verificacion). Subirlo endurece el hash; los valores guardados con otro costo se actualizan solos al ingresar.
    # N debe ser potencia de 2 y la memoria (128 * N * r bytes) no puede pasar del tope de werkzeug (132 MiB).
    password_scrypt_n: int = Field(default=2**17, ge=2**10)
    password_scrypt_r: int = Field(default=8, ge=1, le=32)
    password_scrypt_p: int = Field(default=1, ge=1, le=16)

    @model_validator(mode="after")
    def _costo_scrypt_valido(self):
        n = self.password_scrypt_n
        if n & (n - 1):
            raise ValueError("PASSWORD_SCRYPT_N debe ser una potencia de 2.")
        if 128 * n * self.password_scrypt_r > 132 * 1024 * 1024 - 128 * self.password_scrypt_r * (self.password_scrypt_p + 2):
            raise ValueError("PASSWORD_SCRYPT_N y PASSWORD_SCRYPT_R piden mas de los 132 MiB que admite werkzeug.")
        return self

    @property
    def origenes_websocket(self):
        """Origenes que pueden abrir el canal de tiempo real: los listados y el propio dominio publico; vacio = mismo origen."""
        propios = [self.url_publica.rstrip("/")] if self.url_publica else []
        return list(dict.fromkeys([*self.allowed_origins, *propios]))

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _separar_origenes(cls, valor):
        if isinstance(valor, str):
            return [o.strip() for o in valor.split(",") if o.strip()]
        return valor


@lru_cache
def get_settings() -> Settings:
    return Settings()
