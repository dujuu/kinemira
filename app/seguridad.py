"""Cabeceras HTTP, cookies de sesion y limite de peticiones.

Se apoya en Flask-Talisman (CSP, X-Frame-Options, Referrer-Policy, HSTS,
Permissions-Policy) y Flask-Limiter; aqui solo se declara la politica.
"""

from datetime import timedelta

from flask import request
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix

from app.extensions import limiter, login_manager, talisman
from app.settings import Settings

_CDN = "https://cdn.jsdelivr.net"
_FONT_AWESOME = ["https://kit.fontawesome.com", "https://ka-f.fontawesome.com"]

# style-src admite 'unsafe-inline' porque las plantillas usan atributos style=
# (un nonce no los cubre). Los scripts, en cambio, solo corren si vienen de
# 'self', del CDN de Bootstrap/Font Awesome, o llevan el nonce de la peticion.
CSP = {
    "default-src": "'self'",
    "script-src": ["'self'", _CDN, _FONT_AWESOME[0]],
    "style-src": ["'self'", "'unsafe-inline'", _CDN, _FONT_AWESOME[1]],
    "font-src": ["'self'", "data:", _FONT_AWESOME[1]],
    "img-src": ["'self'", "data:", "blob:", "https://cdn.dribbble.com"],
    "media-src": ["'self'", "blob:", "https:"],
    "connect-src": ["'self'", _FONT_AWESOME[1]],
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}

# La camara la usa la propia app (getUserMedia); nada mas.
PERMISSIONS_POLICY = {"camera": "(self)", "microphone": "()", "geolocation": "()", "payment": "()"}


def _es_estatico():
    return request.endpoint == "static"


def configurar_seguridad(app, s: Settings):
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=s.forzar_https,
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_SECURE=s.forzar_https,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=s.sesion_horas),
        RATELIMIT_STORAGE_URI=s.ratelimit_storage_uri,
        RATELIMIT_DEFAULT=s.limite_por_defecto,
        RATELIMIT_HEADERS_ENABLED=True,
        LIMITE_LOGIN_IP=s.limite_login_ip,
        LIMITE_LOGIN_USUARIO=s.limite_login_usuario,
        LIMITE_CAMBIO_PASSWORD=s.limite_cambio_password,
    )
    if s.proxies_confiables:
        n = s.proxies_confiables
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    # "strong": la sesion se invalida si cambia la IP o el navegador.
    login_manager.session_protection = "strong"

    talisman.init_app(
        app,
        content_security_policy=CSP,
        content_security_policy_nonce_in=["script-src"],
        force_https=s.forzar_https,
        strict_transport_security=s.forzar_https,
        session_cookie_secure=s.forzar_https,
        frame_options="DENY",
        referrer_policy="strict-origin-when-cross-origin",
        permissions_policy=PERMISSIONS_POLICY,
        feature_policy={},
    )
    limiter.init_app(app)

    @app.after_request
    def no_guardar_en_cache(respuesta):
        # Fichas clinicas: que el navegador no las deje en cache ni en "atras".
        if respuesta.mimetype == "text/html" and current_user.is_authenticated:
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta
