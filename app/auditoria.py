"""Auditoría de accesos: quién hizo qué, sobre qué paciente y cuándo.

Se engancha una sola vez a la aplicación (``before_request``/``after_request``)
en lugar de llamarse desde cada vista: una ruta nueva en un blueprint auditado
queda registrada sin que nadie se acuerde de hacerlo. Protege datos de salud
(Ley 19.628 y Ley 21.719): permite responder «¿quién abrió la ficha de este
paciente?» y detectar accesos indebidos.

Qué NO se guarda: contraseñas, cuerpos de formularios ni parámetros de la URL
(una búsqueda por nombre es un dato personal). Se guarda la ruta sin query.
Si escribir el registro falla, la petición del usuario no falla: se deja el
error en el log del servidor.
"""

import logging

from flask import g, request
from flask_login import current_user

log = logging.getLogger("auditoria")

BLUEPRINTS_AUDITADOS = frozenset(
    {"auth", "perfil", "usuarios", "pacientes", "panel", "sesiones", "rutinas", "capsulas", "programa", "seguimiento", "ingreso", "mi", "ejercicios", "auditoria", "grabaciones"}
)
# Rutas sueltas de un blueprint que NO se audita entero: ``vision`` es el modo libre del profesional (abrir la pantalla no toca a ningun
# paciente y una prueba de ``test_auditoria`` lo exige), pero asignar la evaluacion en vivo a un paciente si: queda con el paciente.
ENDPOINTS_AUDITADOS = frozenset({"vision.sesion_asignada"})
_METODOS_IGNORADOS = frozenset({"HEAD", "OPTIONS"})
_MAX_USERNAME, _MAX_AGENTE = 100, 200
_MAX_PACIENTE = 2 ** 31 - 1            # ``Auditoria.paciente_id`` es ``integer``: un id mayor haria fallar el INSERT y el intento se perderia

ETIQUETAS = {
    "auth.login": "Intento de inicio de sesión",
    "auth.logout": "Cierre de sesión",
    "perfil.ver": "Mi perfil",
    "perfil.cambiar_password": "Cambio de contraseña propia",
    "pacientes.listar": "Lista de pacientes",
    "pacientes.nuevo": "Crear paciente",
    "pacientes.ficha": "Ver ficha de paciente",
    "pacientes.editar": "Editar paciente",
    "pacientes.eliminar": "Eliminar paciente",
    "sesiones.nueva": "Registrar sesión",
    "sesiones.editar": "Editar sesión",
    "sesiones.eliminar": "Eliminar sesión",
    "rutinas.nueva": "Crear rutina",
    "rutinas.editar": "Editar rutina",
    "ingreso.formulario": "Ingreso de la persona mayor con su código",
    "ingreso.enlace": "Ingreso de la persona mayor con su enlace",
    "mi.inicio": "Pantalla de inicio de la persona mayor",
    "mi.sesion": "Sesión de ejercicio de la persona mayor",
    "mi.token": "Se preparó una serie de la sesión de la persona mayor",
    "mi.paso": "Se guardó una serie de la sesión de la persona mayor",
    "mi.salir": "La persona mayor cerró su sesión",
    "programa.supervisada": "Abrir una sesión supervisada",
    "programa.supervisada_token": "Se preparó una serie de la sesión supervisada",
    "programa.supervisada_paso": "Se guardó una serie de la sesión supervisada",
    "programa.asignar": "Asignar una cápsula a un paciente",
    "programa.voz": "Activar o desactivar la guía por voz de un paciente",
    "seguimiento.observar": "Anotar una observación sobre un paciente",
    "seguimiento.anular_observacion": "Anular una observación de un paciente",
    "seguimiento.anular_registro": "Anular una evaluación de un paciente",
    "seguimiento.reporte_pdf": "Descargar el reporte de progreso de un paciente (PDF)",
    "seguimiento.datos_xlsx": "Descargar los datos de un paciente (Excel)",
    "panel.resumen": "Panel de pacientes del kinesiólogo",
    "panel.datos_xlsx": "Descargar el panel de todos sus pacientes (Excel)",
    "seguimiento.ajustar": "Ajustar el plan de un paciente (copia la cápsula vigente y la asigna)",
    "programa.finalizar": "Terminar la cápsula vigente de un paciente",
    "programa.quitar": "Quitar una asignación futura de un paciente",
    "capsulas.listar": "Lista de cápsulas",
    "capsulas.nueva": "Componer cápsula nueva",
    "capsulas.editar": "Componer o editar cápsula",
    "capsulas.duplicar": "Duplicar cápsula",
    "capsulas.eliminar": "Eliminar cápsula",
    "rutinas.eliminar": "Eliminar rutina",
    "rutinas.agregar_ejercicio": "Agregar ejercicio a una rutina",
    "rutinas.quitar_ejercicio": "Quitar ejercicio de una rutina",
    "rutinas.mover_ejercicio": "Reordenar ejercicios de una rutina",
    "rutinas.evaluar": "Abrir la evaluación con cámara de un ejercicio",
    "evaluacion.guardada": "Guardar el resultado de una evaluación con cámara",
    "vision.sesion_asignada": "Preparar una evaluación en vivo a nombre de un paciente",
    "rutinas.seleccionar_ejercicio": "Ver rutina y ejercicios",
    "usuarios.listar": "Lista de usuarios",
    "usuarios.nuevo": "Crear usuario",
    "usuarios.editar": "Editar usuario",
    "usuarios.desactivar": "Desactivar usuario",
    "usuarios.reactivar": "Reactivar usuario",
    "usuarios.restablecer": "Restablecer contraseña de usuario",
    "ejercicios.listar": "Biblioteca de ejercicios",
    "ejercicios.editar": "Editar ejercicio",
    "ejercicios.incompatibilidades": "Definir para qué limitaciones no es apto un ejercicio",
    "ejercicios.eliminar": "Eliminar ejercicio",
    "auditoria.listar": "Consultar la auditoría",
    "grabaciones.subir": "Se guardó el video de un ejercicio",
    "grabaciones.ver": "Ver el video de un ejercicio",
    "grabaciones.archivo": "Reproducir el video de un ejercicio (el archivo)",
    "grabaciones.descargar": "Descargar el video de un ejercicio",
    "pacientes.video_autorizado": "Autorizar que se grabe video de los ejercicios de un paciente",
    "pacientes.video_retirado": "Retirar la autorización de video de un paciente",
}
RESULTADOS = {"ok": "Correcto", "fallido": "Fallido", "denegado": "Denegado",
              "bloqueado": "Bloqueado", "error": "Error"}


def etiqueta(accion):
    return ETIQUETAS.get(accion, accion)


def marcar_paciente(id_paciente):
    """Las vistas que resuelven el paciente desde otro id (sesión, rutina) lo anotan aquí."""
    if id_paciente is not None:
        g.auditoria_paciente_id = id_paciente


def registrar_cambio(accion, id_paciente):
    """Anota un cambio que la ruta ya hizo y que el nombre de la ruta no distingue (por ejemplo, autorizar o retirar el video).

    La ruta (``pacientes.editar``) se audita igual al terminar la petición; esto agrega QUÉ cambió, con quién y sobre qué paciente.
    Si no se puede escribir, la petición no falla: se deja el error en el log, como en el resto de la auditoría."""
    try:
        actor = g.get("auditoria_actor") or _actor() or {}
        registrar({
            "usuario_id": actor.get("usuario_id"), "username": actor.get("username"), "rol": actor.get("rol"), "accion": accion,
            "metodo": request.method, "ruta": request.path, "paciente_id": id_paciente, "estado_http": 200, "resultado": "ok",
            "ip": request.remote_addr, "agente": (request.user_agent.string or "")[:_MAX_AGENTE] or None,
        })
    except Exception:
        log.exception("No se pudo registrar el cambio %s", accion)


def _auditable():
    if request.method in _METODOS_IGNORADOS or (request.blueprint not in BLUEPRINTS_AUDITADOS and request.endpoint not in ENDPOINTS_AUDITADOS):
        return False
    # Entrar a la pantalla de login no es un acceso; sí lo es intentar ingresar.
    return not (request.endpoint == "auth.login" and request.method == "GET")


def _actor():
    if not current_user.is_authenticated:
        return None
    return {"usuario_id": getattr(current_user, "id", None),
            "username": getattr(current_user, "username", None),
            "rol": getattr(current_user, "rol", None)}


def _resultado(estado, es_login):
    if estado == 429:
        return "bloqueado"
    if estado in (401, 403):
        return "denegado"
    if estado >= 500:
        return "error"
    if estado >= 400:
        return "fallido"
    # El login que vuelve a mostrar el formulario (200) es un ingreso fallido.
    if es_login and estado == 200 and not current_user.is_authenticated:
        return "fallido"
    return "ok"


def construir_evento(respuesta):
    es_login = request.endpoint == "auth.login"
    actor = g.get("auditoria_actor") or _actor() or {}
    username = actor.get("username")
    if es_login and not username:
        username = (request.form.get("nombreUsuario") or "").strip()[:_MAX_USERNAME] or None
    paciente = g.get("auditoria_paciente_id")
    if paciente is None:
        paciente = (request.view_args or {}).get("id_paciente")
    if isinstance(paciente, int) and paciente > _MAX_PACIENTE:
        # Sin ficha posible: el evento se guarda igual (usuario, ruta, resultado) pero sin el numero, que no cabe en la columna y haria perder la fila.
        log.warning("Auditoria: id de paciente fuera de rango (%d) en %s por %s", paciente, request.endpoint, username)
        paciente = None
    return {
        "usuario_id": actor.get("usuario_id"),
        "username": username,
        "rol": actor.get("rol"),
        "accion": request.endpoint,
        "metodo": request.method,
        "ruta": request.path,
        "paciente_id": paciente,
        "estado_http": respuesta.status_code,
        "resultado": _resultado(respuesta.status_code, es_login),
        "ip": request.remote_addr,
        "agente": (request.user_agent.string or "")[:_MAX_AGENTE] or None,
    }


def registrar(evento):
    from app.repositories import get_repo
    log.info("accion=%s usuario=%s paciente=%s resultado=%s estado=%s ip=%s",
             evento["accion"], evento["username"], evento["paciente_id"],
             evento["resultado"], evento["estado_http"], evento["ip"])
    get_repo().como_servicio().registrar_auditoria(evento)     # la auditoria no depende de los permisos de quien actua


def register_auditoria(app):
    @app.before_request
    def _recordar_actor():
        # Antes de la vista: en el logout el usuario ya no existe al terminar.
        try:
            if _auditable():
                g.auditoria_actor = _actor()
        except Exception:
            log.exception("No se pudo identificar al actor de la auditoría")

    @app.after_request
    def _auditar(respuesta):
        try:
            if _auditable():
                registrar(construir_evento(respuesta))
        except Exception:
            log.exception("No se pudo registrar la auditoría de %s", request.endpoint)
        return respuesta
