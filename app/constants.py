"""Constantes de dominio y mensajes de usuario compartidos por la aplicacion.

No importa Flask ni la app: se puede usar desde formularios, servicios y tests.
"""

ROLES = ("Administrador", "Kinesiologo")     # los que se crean desde la gestion de cuentas
ROL_PACIENTE = "Paciente"                     # la crea el kinesiologo desde la ficha (codigo de acceso)
ROLES_CON_SESION = ROLES + (ROL_PACIENTE,)
ROL_POR_PARAMETRO = {"administrador": "Administrador", "kinesiologo": "Kinesiologo"}

GENEROS = (("femenino", "Femenino"), ("masculino", "Masculino"))
EVALUACIONES = ("No logrado", "Medianamente logrado", "Cumple las expectativas")
OBJETIVOS_RUTINA = (
    ("salud", "Mejorar la salud física"),
    ("fuerza", "Aumentar la fuerza muscular"),
    ("flexibilidad", "Mejorar la flexibilidad"),
)
# Movimientos que el motor de visión sabe evaluar (claves de app/functions.EJERCICIOS_VALIDOS, sin
# la de depuración «dibujar_articulaciones»); un test comprueba que no se desalineen.
EJERCICIOS_CAMARA = (
    ("squat", "Sentadilla"),
    ("pushup", "Flexión de brazos"),
    ("sit_to_stand", "Sentarse y pararse (sit-to-stand)"),
    ("knee_extension", "Extensión de rodilla sentado"),
    # Ejercicios de Otago medidos con un perfil de app/vision_perfiles.py (umbrales SIN CALIBRAR: docs/calibracion_otago.md).
    ("ankle_pump", "Movimientos del tobillo (sentado)"),
    ("knee_flexion", "Flexión de rodilla de pie (posterior del muslo)"),
    ("heel_raise", "Elevaciones de talón (sobre las puntas)"),
    ("toe_raise", "Levantar las puntillas (apoyado en los talones)"),
    ("knee_bend", "Flexión de rodillas (a medio camino)"),
    ("hip_abduction", "Elevación lateral de la pierna (cadera)"),
    # Agregados el 12/11/2026 (los 15 que faltaban): cuentan repeticiones, segundos, pasos, vueltas o minutos según el perfil.
    ("head_turn", "Giro de cabeza (a cada lado)"),
    ("neck_retraction", "Barbilla hacia atrás (cuello)"),
    ("back_extension", "Extensión de la espalda (de pie)"),
    ("trunk_rotation", "Giro del tronco (a cada lado)"),
    ("tandem_stand", "Postura de talón a punta (sostenida)"),
    ("one_leg_stand", "Apoyo en una pierna (sostenido)"),
    ("side_walk", "Pasos hacia el lado"),
    ("walk_backward", "Pasos hacia atrás"),
    ("tandem_walk", "Pasos de talón a punta"),
    ("tandem_walk_backward", "Pasos de talón a punta hacia atrás"),
    ("heel_walk", "Pasos sobre los talones"),
    ("toe_walk", "Pasos sobre las puntas"),
    ("figure_eight", "Caminar en ocho (vueltas)"),
    ("stair_step", "Subir y bajar escalones"),
    ("walking_plan", "Caminata (minutos caminando)"),
)
# Objetivos de una capsula (los de la rutina mas el equilibrio, que es el fin del Programa Otago).
OBJETIVOS_CAPSULA = OBJETIVOS_RUTINA + (("equilibrio", "Mejorar el equilibrio y prevenir caídas"),)
MAX_EJERCICIOS_CAPSULA = 30
SERIES_RANGO = (1, 10)
CANTIDAD_RANGO = (1, 999)
DESCANSO_RANGO = (0, 600)   # segundos entre series; Otago indica 1-2 minutos para fortalecer
TOBILLERA_RANGO = (0, 20)   # kg
FRECUENCIA_RANGO = (1, 7)   # sesiones por semana
FRECUENCIA_OTAGO = 3        # el manual pide ejercitar 3 veces por semana con un dia de descanso

# Categorias de la biblioteca = bloques del Programa de Ejercicios de Otago (adultos mayores).
CATEGORIAS_EJERCICIO = (
    ("flexibilidad", "Flexibilidad (calentamiento)"),
    ("fortalecimiento", "Fortalecimiento"),
    ("equilibrio", "Equilibrio"),
    ("caminata", "Caminata"),
)
UNIDADES_DOSIS = (("repeticiones", "repeticiones"), ("segundos", "segundos"), ("pasos", "pasos"),
                  ("minutos", "minutos"), ("vueltas", "vueltas"))
NIVELES_OTAGO = ("A", "B", "C", "D")
APOYOS = (
    ("con_apoyo", "Con apoyo"),
    ("sin_apoyo", "Sin apoyo"),
    ("ayuda_de_marcha", "Con ayuda para caminar"),
    ("dos_manos", "Dos manos de apoyo"),
    ("una_mano", "Una mano de apoyo"),
)
PESTANAS_FICHA = ("datos", "sesiones", "rutinas", "programa", "historial", "evolucion")

LARGO_NOMBRE = 100
POR_PAGINA = 10
PESO_RANGO = (20, 300)
ESTATURA_RANGO = (1.0, 2.2)
ANIO_NACIMIENTO_MINIMO = 1900

MSG_REVISA = "Revisa los campos marcados."
MSG_CARGA_ERROR = "No pudimos cargar la información. Intenta de nuevo."
MSG_GUARDADO_ERROR = "No pudimos guardar los cambios. Intenta de nuevo."
MSG_CREDENCIALES = "Usuario o contraseña incorrectos."
MSG_CUENTA_DESACTIVADA = "Tu cuenta está desactivada. Contacta a un administrador."
MSG_ROL_INVALIDO = "Tu cuenta no tiene un rol válido. Contacta a un administrador."
MSG_LOGIN_ERROR = "No pudimos iniciar tu sesión. Intenta de nuevo en un momento."
MSG_PASSWORD_TEMPORAL = "Tu contraseña es temporal. Cámbiala para continuar."
MSG_USUARIO_NO_ENCONTRADO = "No encontramos a ese usuario."
