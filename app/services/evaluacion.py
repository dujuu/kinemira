"""Token firmado de una sesión de evaluación con cámara (sin Flask salvo la clave).

La página de evaluación lo emite y el canal de tiempo real lo exige: ata usuario,
paciente, rutina, ejercicio y tipo de movimiento. Así el navegador no puede declarar
que evalúa otro ejercicio ni a otro paciente (HU-03) y el servidor sabe a qué
paciente pertenece el resultado que guardará (HU-04).
"""

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SAL = "evaluacion-camara"
MODO_PRESENCIAL = "presencial"   # ``Registros.modo`` de la evaluacion en vivo que el kinesiologo asigna a un paciente (sin rutina ni capsula)
VIGENCIA_SEGUNDOS = 6 * 3600   # una sesion de evaluacion no dura horas; esto cubre una jornada corta
CLAVES = ("usuario", "paciente", "ejercicio", "tipo")      # las que todo token trae
# Solo las sesiones de una capsula (HU-15 / HU-17) agregan estas: de que capsula y asignacion viene la serie, cual,
# quien la conduce y cuantas repeticiones se piden. Una evaluacion suelta desde una rutina no las lleva.
# ``autoriza_video`` (solo si es True) dice que el paciente autorizaba el video cuando se emitio el token: asi el canal de tiempo real
# decide si da el ticket de grabacion SIN leer la base al iniciar la sesion. Si falta, es «no autorizado».
EXTRAS = ("rutina", "item", "capsula", "item_capsula", "asignacion", "serie", "modo", "objetivo", "sesion", "lado", "medicion",
          "autoriza_video")


def _serializador(secreto):
    return URLSafeTimedSerializer(secreto, salt=SAL)


def emitir(secreto, *, usuario, paciente, ejercicio, tipo, **extras):
    """Token firmado de una sesion de evaluacion. ``extras`` solo admite las claves de ``EXTRAS``."""
    desconocidas = set(extras) - set(EXTRAS)
    if desconocidas:
        raise ValueError(f"Claves de token no permitidas: {sorted(desconocidas)}")
    datos = {"usuario": usuario, "paciente": paciente, "ejercicio": ejercicio, "tipo": tipo,
             **{k: v for k, v in extras.items() if v is not None}}
    return _serializador(secreto).dumps(datos)


def verificar(secreto, token, usuario, max_age=VIGENCIA_SEGUNDOS, con_marca=False):
    """Datos del token si la firma es valida, no vencio y es del ``usuario``; si no, None.

    Con ``con_marca`` devuelve ``(datos, instante_de_emision)`` (o None): sirve para comprobar cuanto tiempo paso desde
    que el servidor emitio el token."""
    if not token or not isinstance(token, str):
        return None
    try:
        datos, marca = _serializador(secreto).loads(token, max_age=max_age, return_timestamp=True)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(datos, dict) or any(k not in datos for k in CLAVES) or str(datos["usuario"]) != str(usuario):
        return None
    return (datos, marca) if con_marca else datos
