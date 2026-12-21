"""Cabeceras HTTP, cookies de sesion y limite de peticiones.

Se apoya en Flask-Talisman (CSP, X-Frame-Options, Referrer-Policy, HSTS,
Permissions-Policy) y Flask-Limiter; aqui solo se declara la politica.
"""

from datetime import timedelta

from flask import Request, request
from flask_login import current_user
from werkzeug.datastructures import ImmutableMultiDict
from werkzeug.middleware.proxy_fix import ProxyFix

from app.extensions import limiter, login_manager, talisman
from app.services import grabaciones
from app.settings import Settings
from app.zonas import SesionPorZona

# Todo se sirve desde el propio servidor (Bootstrap y Font Awesome en
# static/vendor): no se permite ningun origen externo. Ni scripts ni estilos en
# linea: los scripts en linea solo corren con el nonce de la peticion y los
# estilos van en archivos CSS (los atributos style= no estan permitidos).
CSP = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self'",
    "font-src": "'self'",
    "img-src": ["'self'", "data:", "blob:"],
    "media-src": ["'self'", "blob:"],
    "connect-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}

# La camara la usa la propia app (getUserMedia); nada mas.
PERMISSIONS_POLICY = {"camera": "(self)", "microphone": "()", "geolocation": "()", "payment": "()"}


class SolicitudSinNulos(Request):
    """Quita el caracter NUL (\\x00) de los textos de un formulario. Postgres no puede guardarlo («cannot contain NUL») y cualquier campo
    de texto que lo recibia respondia 500; nadie lo escribe a proposito (viene de pegar basura de otro programa), asi que se descarta."""

    def _load_form_data(self):
        super()._load_form_data()
        form = self.__dict__.get("form")
        if form and any("\x00" in v for v in form.values()):
            self.__dict__["form"] = ImmutableMultiDict([(k, v.replace("\x00", "")) for k, v in form.items(multi=True)])


def _es_estatico():
    return request.endpoint == "static"


def configurar_seguridad(app, s: Settings):
    app.request_class = SolicitudSinNulos
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_DURATION=timedelta(days=30),   # la persona mayor no vuelve a escribir su codigo cada dia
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
        LIMITE_INGRESO_IP=s.limite_ingreso_ip,
        LIMITE_LOGIN_USUARIO=s.limite_login_usuario,
        LIMITE_CAMBIO_PASSWORD=s.limite_cambio_password,
        LIMITE_REPORTE=s.limite_reporte,
    )
    if s.proxies_confiables:
        n = s.proxies_confiables
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

    # Una cookie de sesion para el personal y otra para la persona mayor (app/zonas.py): conviven en el mismo navegador.
    app.session_interface = SesionPorZona()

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

    @app.before_request
    def acotar_la_subida_de_video():
        """Tope del cuerpo de la subida de video (``GRABACIONES_MAX_MB`` y un margen), puesto ANTES de que nada lo lea.

        Tiene que registrarse antes que ``csrf.init_app``: la verificación CSRF lee el formulario entero, y sin tope un cuerpo gigante
        se copiaría al disco antes de que la ruta pudiera decir que no. Lo que declare pesar más se rechaza con 413 sin leerlo; y sin
        sesión el tope es diminuto (``grabaciones.TOPE_SIN_SESION``): a un anónimo no se le lee 30 MB para decirle que no."""
        if request.endpoint == "grabaciones.subir":
            request.max_content_length = grabaciones.tope_de_subida(current_user.is_authenticated)

    @app.after_request
    def no_guardar_en_cache(respuesta):
        # Fichas clinicas: que el navegador no las deje en cache ni en "atras".
        if respuesta.mimetype == "text/html" and current_user.is_authenticated:
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta
