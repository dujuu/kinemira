"""Dos zonas de sesion en el mismo navegador: el personal clinico y la persona mayor (paciente).

PROBLEMA. Flask guarda la sesion en UNA cookie por navegador. Si el kinesiologo abre en ese navegador el enlace de
una persona mayor, ``login_user`` del paciente sobrescribia la sesion del kinesiologo (y despues ``/login`` mandaba
al kinesiologo a ``/mi`` porque ya habia alguien dentro).

DISEÑO. Cada zona tiene su PROPIA cookie de sesion firmada, con otro nombre, y ninguna lee ni escribe la de la otra:

* zona del paciente: ``/mi/*``, ``/ingreso*`` y los dos canales compartidos que la pantalla del paciente usa y que
  declaran su zona con ``?zona=paciente`` (``/socket.io`` y ``/grabaciones/subir``; un navegador no deja poner
  cabeceras propias en un WebSocket, y la direccion si viaja siempre);
* zona del personal: todo lo demas.

Elegir la zona con ese parametro no da ningun poder: solo decide cual de las DOS cookies del propio navegador se lee, y
cada una ya trae su usuario. La cuenta de la persona mayor vive 30 dias en su cookie (antes la mantenia la cookie
``remember_token``); la del personal sigue acotada por ``SESION_HORAS``.
"""

from flask import has_request_context, request
from flask.sessions import SecureCookieSessionInterface
from itsdangerous import BadSignature

ZONA_PERSONAL = "personal"
ZONA_PACIENTE = "paciente"
COOKIE_PACIENTE = "kinemira_paciente"

# Zona fija por ruta.
_PREFIJOS_PACIENTE = ("/mi", "/ingreso")
# Canales compartidos con el personal: la zona la declara la pagina que los usa.
_RUTAS_COMPARTIDAS = ("/socket.io", "/grabaciones/subir")


def _empieza_con(ruta, prefijo):
    return ruta == prefijo or ruta.startswith(prefijo + "/")


def zona_de(peticion=None):
    """``"paciente"`` o ``"personal"`` para la peticion (por defecto, la actual)."""
    if peticion is None:
        if not has_request_context():
            return ZONA_PERSONAL
        peticion = request
    ruta = peticion.path or "/"
    if any(_empieza_con(ruta, p) for p in _PREFIJOS_PACIENTE):
        return ZONA_PACIENTE
    if any(_empieza_con(ruta, p) for p in _RUTAS_COMPARTIDAS) and peticion.args.get("zona") == ZONA_PACIENTE:
        return ZONA_PACIENTE
    return ZONA_PERSONAL


def rol_permitido_en_la_zona(rol, peticion=None):
    """La cuenta de la persona mayor solo vale en su zona y la del personal solo en la suya (defensa en profundidad:
    aunque una cookie antigua o ajena trajera un usuario del otro tipo, no inicia sesion en esta zona)."""
    es_paciente = rol == "Paciente"
    return es_paciente == (zona_de(peticion) == ZONA_PACIENTE)


class SesionPorZona(SecureCookieSessionInterface):
    """Cookie de sesion aparte para la zona del paciente; el resto es la sesion firmada de siempre."""

    def get_cookie_name(self, app):
        if zona_de() == ZONA_PACIENTE:
            return COOKIE_PACIENTE
        return super().get_cookie_name(app)

    def _vigencia(self, app):
        if zona_de() == ZONA_PACIENTE:
            return app.config["REMEMBER_COOKIE_DURATION"]
        return app.permanent_session_lifetime

    def open_session(self, app, request):
        s = self.get_signing_serializer(app)
        if s is None:
            return None
        valor = request.cookies.get(self.get_cookie_name(app))
        if not valor:
            return self.session_class()
        try:
            return self.session_class(s.loads(valor, max_age=int(self._vigencia(app).total_seconds())))
        except BadSignature:
            return self.session_class()

    def get_expiration_time(self, app, session):
        if session.permanent:
            from datetime import datetime, timezone
            return datetime.now(timezone.utc) + self._vigencia(app)
        return None
