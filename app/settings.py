"""Configuracion tipada y validada desde variables de entorno o .env.

pydantic-settings valida al arrancar: si falta una variable o la clave secreta
es demasiado corta, la app no inicia (falla temprano, con un mensaje claro) en
vez de arrancar mal configurada. Las variables de entorno tienen prioridad
sobre el archivo .env.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

RAIZ = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", extra="ignore")

    # Secretos
    flask_secret_key: SecretStr = Field(min_length=32)
    supabase_url: str
    supabase_service_role_key: SecretStr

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

    sesion_horas: int = Field(default=8, ge=1, le=72)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _separar_origenes(cls, valor):
        if isinstance(valor, str):
            return [o.strip() for o in valor.split(",") if o.strip()]
        return valor


@lru_cache
def get_settings() -> Settings:
    return Settings()
