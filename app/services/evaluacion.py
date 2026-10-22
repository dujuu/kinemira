"""Token firmado de una sesión de evaluación con cámara (sin Flask salvo la clave).

La página de evaluación lo emite y el canal de tiempo real lo exige: ata usuario,
paciente, rutina, ejercicio y tipo de movimiento. Así el navegador no puede declarar
que evalúa otro ejercicio ni a otro paciente (HU-03) y el servidor sabe a qué
paciente pertenece el resultado que guardará (HU-04).
"""

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SAL = "evaluacion-camara"
VIGENCIA_SEGUNDOS = 6 * 3600   # una sesion de evaluacion no dura horas; esto cubre una jornada corta
CLAVES = ("usuario", "paciente", "rutina", "item", "ejercicio", "tipo")


def _serializador(secreto):
    return URLSafeTimedSerializer(secreto, salt=SAL)


def emitir(secreto, *, usuario, paciente, rutina, item, ejercicio, tipo):
    datos = {"usuario": usuario, "paciente": paciente, "rutina": rutina, "item": item,
             "ejercicio": ejercicio, "tipo": tipo}
    return _serializador(secreto).dumps(datos)


def verificar(secreto, token, usuario, max_age=VIGENCIA_SEGUNDOS):
    """Datos del token si la firma es valida, no vencio y es del ``usuario``; si no, None."""
    if not token or not isinstance(token, str):
        return None
    try:
        datos = _serializador(secreto).loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(datos, dict) or any(k not in datos for k in CLAVES):
        return None
    return datos if str(datos["usuario"]) == str(usuario) else None
