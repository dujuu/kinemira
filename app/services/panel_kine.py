"""Panel del kinesiologo: todos sus pacientes en una sola vista, con quien necesita atencion primero. Sin Flask ni base de datos.

Une lo que ya calculan ``adherencia`` (¿viene entrenando?), ``panel`` (¿con que volumen y calidad, y hacia donde va?) y
``progresion`` (¿hay ejercicios de fuerza que ajustar?) para responder una pregunta: ¿a quien miro primero?

El nivel es una ayuda para ordenar, no un diagnostico: advierte, nunca bloquea. Los criterios son heuristicas propias,
``PENDIENTE_VALIDAR`` por el kinesiologo del cliente (igual que el umbral de dias sin actividad):

* ``atencion``: sin actividad desde hace mas del umbral de adherencia, o la calidad del movimiento viene bajando.
* ``revisar``:  entrena menos que antes, solo entrena cuando viene al centro (ningun dia en casa; ver ``lugar``), o tiene ejercicios de
  fuerza que ajustar (ver ``progresion``).
* ``al_dia``:   tiene resultados y nada de lo anterior.
* ``sin_datos``: todavia no hay resultados medidos en las semanas que muestra el panel."""

from collections import Counter

from app.services import panel, progresion
from app.utils import formato

NIVELES = ("atencion", "revisar", "al_dia", "sin_datos")
SEMANAS_CALIDAD = 4         # la calidad «reciente» mira las ultimas cuatro semanas (la en curso incluida)


def agrupar_por_paciente(registros):
    """``{id_paciente: [series]}`` conservando el orden (de la mas antigua a la mas reciente)."""
    salida = {}
    for r in registros:
        salida.setdefault(r.get("fk_id_paciente"), []).append(r)
    return salida


def _fila(paciente, registros, adherencia, hoy):
    resumen = panel.resumen(registros, hoy)
    sugeridas = progresion.sugerencias(registros)
    desde = panel.inicio_de_ventana(hoy, SEMANAS_CALIDAD)
    reciente = panel.totales([r for r in registros if (panel.dia_de_serie(r) or desde) >= desde])
    estado = (adherencia or {}).get("estado")
    lugares = resumen["lugares"]
    atencion, revisar = [], []
    if estado == "abandono":
        atencion.append(f"Sin actividad hace {adherencia['dias_sin_actividad']} días")
    if resumen["tendencia_calidad"] == "baja":
        atencion.append("La calidad del movimiento viene bajando")
    if resumen["tendencia_volumen"] == "baja":
        revisar.append("Hace menos ejercicio que antes")
    if lugares["solo_presencial"]:
        revisar.append(f"Solo entrena cuando viene al centro: ningún día en casa en las últimas {lugares['semanas']} semanas")
    if sugeridas:
        n = len(sugeridas)
        revisar.append(f"{n} ejercicio{'s' if n > 1 else ''} de fuerza por ajustar")
    # Todos los motivos se muestran, pero el nivel es el del mas grave: ayuda a ordenar, no oculta nada.
    nivel = "atencion" if atencion else "revisar" if revisar else "al_dia" if resumen["totales"]["series"] else "sin_datos"
    motivos = atencion + revisar
    return {
        "id": paciente.get("id_paciente"), "nombre": paciente.get("nombre_completo") or "Sin nombre",
        "edad": formato.edad_texto(paciente.get("fecha_nacimiento"), vacio="No registrada"),
        "adherencia": adherencia, "nivel": nivel, "motivos": motivos,
        "sesiones_semana": resumen["semanas"][-1]["sesiones"], "series_ventana": resumen["totales"]["series"],
        "ultima_actividad": resumen["totales"]["ultima"],
        "calidad_reciente": reciente["calidad"], "lugares": lugares, "tendencia_volumen": resumen["tendencia_volumen"],
        "tendencia_calidad": resumen["tendencia_calidad"], "sugerencias": sugeridas, "semanas": resumen["semanas"],
        "mini": panel.barras([s["sesiones"] for s in resumen["semanas"]], 120, 32, 2),
    }


def filas(pacientes, registros_por_paciente, estados, hoy):
    """Una fila por paciente, ordenada: primero quien necesita atencion, luego por nombre."""
    salida = [_fila(p, registros_por_paciente.get(p.get("id_paciente"), []), estados.get(p.get("id_paciente")), hoy) for p in pacientes]
    salida.sort(key=lambda f: (NIVELES.index(f["nivel"]), f["nombre"].lower(), f["id"] or 0))
    return salida


def resumen_del_grupo(filas_):
    """Conteos para la cabecera del panel."""
    por_nivel = Counter(f["nivel"] for f in filas_)
    return {"pacientes": len(filas_), "atencion": por_nivel["atencion"], "revisar": por_nivel["revisar"],
            "al_dia": por_nivel["al_dia"], "sin_datos": por_nivel["sin_datos"],
            "sugerencias": sum(len(f["sugerencias"]) for f in filas_)}
