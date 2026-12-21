"""Excel de los datos de un paciente (y del grupo de un kinesiologo) con openpyxl.

Sirve para lo que un PDF no permite: ordenar, filtrar, hacer tablas dinamicas o graficos propios. Por eso los numeros van como
NUMEROS (no como texto), las fechas como fechas y cada hoja es una tabla rectangular con su fila de encabezados, filtros y la
primera fila fija.

Contiene datos de salud: nace identificado (a quien pertenece, quien lo genero y cuando) y lo que el sistema no tiene registrado
se dice («No registrado»), no se completa. La descarga queda en la auditoria y el nombre del archivo no lleva el nombre de la persona.

Todo texto que viene de la base (nombres, observaciones) se escribe como TEXTO, nunca como formula: una observacion que empiece
con «=» no debe ejecutarse al abrir el archivo en Excel."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.services import lugar
from app.utils import formato

MARCA = "Kinemira"
FORMATO_FECHA, FORMATO_HORA, FORMATO_PORCENTAJE, FORMATO_DECIMAL = "dd-mm-yyyy", "hh:mm", "0%", "0.0"
CABECERA = PatternFill("solid", start_color="E5E7EB")
CONFIDENCIAL = "Documento confidencial: contiene datos de salud. Uso exclusivo del equipo clínico a cargo."
NIVELES = {"atencion": "Atención", "revisar": "Revisar", "al_dia": "Al día", "sin_datos": "Sin datos"}
ESTADOS = {"al_dia": "Al día", "abandono": "Sin actividad reciente", "aun_sin_actividad": "Aún no ha entrenado",
           "aun_no_empieza": "El plan aún no empieza", "sin_plan": "Sin cápsula vigente"}
TENDENCIAS = {"mejora": "Mejora", "baja": "Baja", "estable": "Estable", None: "Pocos datos"}
ACCIONES = {"subir": "Subir la exigencia", "bajar": "Bajar la exigencia", "tecnica": "Revisar la técnica"}


TOPE_CELDA = 32767                  # lo que cabe en una celda de Excel


def _limpio(valor):
    """Un texto con caracteres de control (un nombre pegado de otro programa, un NUL) hace fallar a openpyxl y se perdia el archivo
    entero: se quitan esos caracteres y se recorta a lo que cabe en una celda."""
    return ILLEGAL_CHARACTERS_RE.sub("", valor)[:TOPE_CELDA] if isinstance(valor, str) else valor


def _escribir(hoja, fila, columna, valor, formato=None, negrita=False):
    valor = _limpio(valor)
    celda = hoja.cell(row=fila, column=columna, value=valor)
    if isinstance(valor, str):
        celda.data_type = "s"            # texto, nunca formula (ver el encabezado del modulo)
    if formato:
        celda.number_format = formato
    if negrita:
        celda.font = Font(bold=True)
    return celda


def _tabla(hoja, encabezados, filas, formatos=(), fila_inicial=1, anchos=None):
    """Tabla con encabezados en negrita y fondo, filtros, primera fila fija y columnas del ancho de su contenido.
    ``formatos``: ``{indice_de_columna_desde_0: formato_numerico}``."""
    formatos = dict(formatos)
    for c, texto in enumerate(encabezados, start=1):
        celda = _escribir(hoja, fila_inicial, c, texto, negrita=True)
        celda.fill, celda.alignment = CABECERA, Alignment(wrap_text=True, vertical="center")
    for f, fila in enumerate(filas, start=fila_inicial + 1):
        for c, valor in enumerate(fila, start=1):
            _escribir(hoja, f, c, valor, formatos.get(c - 1))
    if filas:
        hoja.auto_filter.ref = f"A{fila_inicial}:{get_column_letter(len(encabezados))}{fila_inicial + len(filas)}"
    hoja.freeze_panes = hoja.cell(row=fila_inicial + 1, column=1)
    for c, texto in enumerate(encabezados, start=1):
        largo = max([len(str(texto))] + [len(str(f[c - 1])) for f in filas if c - 1 < len(f) and f[c - 1] is not None])
        hoja.column_dimensions[get_column_letter(c)].width = (anchos or {}).get(c - 1, min(max(largo + 2, 10), 60))


def _pares(hoja, pares, ancho_clave=34, ancho_valor=70):
    """Hoja de «dato: valor» (identificacion y resumen)."""
    for f, (clave, valor, *numero) in enumerate(pares, start=1):
        if clave is None:
            continue
        _escribir(hoja, f, 1, clave, negrita=True)
        _escribir(hoja, f, 2, valor, numero[0] if numero else None).alignment = Alignment(wrap_text=True, horizontal="left", vertical="top")
    hoja.column_dimensions["A"].width, hoja.column_dimensions["B"].width = ancho_clave, ancho_valor


def _local(valor):
    """Instante de la base a (fecha, hora) de Chile, sin zona (Excel no admite fechas con zona horaria)."""
    momento = formato.a_datetime_local(valor)
    if momento is None:
        return None, None
    momento = momento.astimezone(formato.ZONA).replace(tzinfo=None) if momento.tzinfo else momento
    return momento.date(), momento.time().replace(second=0, microsecond=0)


def _numero(valor):
    n = formato.a_numero(valor)
    return None if n is None else float(n)


def _fila_de_serie(r):
    fecha, hora = _local(r.get("finalizado_en") or r.get("iniciado_en"))
    ejercicio = r.get("Ejercicios") or {}
    return [fecha, hora, ejercicio.get("nombre") or "Ejercicio eliminado", ejercicio.get("tipo") or "", r.get("serie"),
            r.get("repeticiones"), r.get("repeticiones_objetivo"), ejercicio.get("unidad_dosis") or "repeticiones",
            _numero(r.get("duracion")), r.get("medicion") or "camara", r.get("modo") or "", lugar.TEXTO[lugar.de_registro(r)], r.get("repeticiones_incompletas"),
            r.get("movimientos_bruscos"), r.get("alertas_asimetria"), _numero(r.get("rango_medio")), _numero(r.get("asimetria_maxima")),
            r.get("motivo_fin") or ""]


SERIES_ENCABEZADOS = ["Fecha", "Hora", "Ejercicio", "Tipo", "Serie", "Cantidad", "Cantidad pedida", "Unidad", "Duración (s)",
                      "Medición", "Modo", "Dónde", "Repeticiones incompletas", "Movimientos bruscos", "Alertas de asimetría",
                      "Rango medio", "Asimetría máxima", "Cómo terminó"]


def _hoja_semanal(hoja, semanas):
    encabezados = ["Semana desde", "Semana hasta", "Estado", "Días con actividad", "Días en casa", "Días presenciales", "Series",
                   "Ejercicios distintos", "Repeticiones", "Segundos", "Declaradas", "Calidad (repeticiones sin alertas)"]
    filas = [[s["desde"], s["hasta"], "En curso" if s["en_curso"] else "Cerrada", s["sesiones"], s["dias_casa"], s["dias_presencial"],
              s["series"], s["ejercicios"], s["repeticiones"], s["segundos"], s["declaradas"], s["calidad"]] for s in semanas]
    _tabla(hoja, encabezados, filas, {0: FORMATO_FECHA, 1: FORMATO_FECHA, 11: FORMATO_PORCENTAJE})


def paciente(d, registros):
    """Bytes del .xlsx de un paciente. ``d`` es el diccionario de ``services/reporte.py``; ``registros``, sus series guardadas."""
    libro = Workbook()
    p, a, r = d["paciente"], d["adherencia"], d["rendimiento"]
    hoja = libro.active
    hoja.title = "Resumen"
    t = r["totales"]
    pares = [("Reporte de datos del paciente", MARCA, None), (None, None), ("Aviso", CONFIDENCIAL),
             ("Paciente", p["nombre"]), ("Edad", f"{p['edad']}"), ("Fecha de nacimiento", formato.a_fecha(p["fecha_nacimiento"]), FORMATO_FECHA),
             ("Sexo", p["genero"].capitalize()), ("Limitación física", p["limitacion"]),
             ("Peso / estatura", f"{p['peso']} kg / {p['estatura']} m"), ("Número de paciente en Kinemira", p["id"]),
             ("Profesional a cargo", d["profesional"]), ("Generado", formato.a_datetime_local(d["generado_en"]).replace(tzinfo=None), "dd-mm-yyyy hh:mm"),
             (None, None), ("Plan vigente", f"{d['plan']['nombre']} ({d['plan']['frecuencia']} veces por semana)" if d["plan"] else "Sin cápsula vigente"),
             ("Adherencia (semanas cerradas)", (a["porcentaje"] / 100) if a and a["porcentaje"] is not None else "Sin semanas completas para comparar",
              FORMATO_PORCENTAJE if a and a["porcentaje"] is not None else None),
             ("Sesiones hechas / esperadas", f"{a['hechas']} de {a['esperadas']}" if a else "—"),
             ("Última actividad", t["ultima"] or "Sin actividad registrada", FORMATO_FECHA if t["ultima"] else None),
             (None, None), ("Días con actividad (total)", t["sesiones"]), ("   de ellos, en casa", t["dias_casa"]),
             ("   de ellos, presenciales", t["dias_presencial"]),
             ("Entrena en casa (últimas 4 semanas)", "Solo cuando viene al centro" if r["lugares"]["solo_presencial"]
              else f"{r['lugares']['casa']} días en casa y {r['lugares']['presencial']} presenciales"),
             ("Series guardadas (total)", t["series"]),
             ("Repeticiones (total)", t["repeticiones"]), ("Segundos (total)", t["segundos"]),
             ("Calidad general", t["calidad"] if t["calidad"] is not None else "Sin repeticiones contadas", FORMATO_PORCENTAJE if t["calidad"] is not None else None),
             ("Tendencia del volumen", r["texto_volumen"] or "Pocas semanas para comparar (se necesitan tres)"),
             ("Tendencia de la calidad", r["texto_calidad"] or "Pocas semanas para comparar (se necesitan tres)"),
             (None, None), ("Nota", "Calidad = proporción de repeticiones sin repetición incompleta, movimiento brusco, asimetría ni error de forma, "
                                    "calculada sobre los avisos que registra la cámara. La semana en curso no entra en las tendencias. «En casa» es lo que la persona hizo sola "
                                    "desde su pantalla; «presencial», lo que hizo con el kinesiólogo.")]
    _pares(hoja, pares)

    _hoja_semanal(libro.create_sheet("Por semana"), r["semanas"])

    h = libro.create_sheet("Por ejercicio")
    _tabla(h, ["Ejercicio", "Se mide en", "Sesiones", "Primera vez", "Primer valor", "Última vez", "Último valor", "Mejor valor", "Comparación"],
           [[x["nombre"], x["unidad"], x["sesiones"], x["primera"], x["primer_valor"], x["ultima"], x["ultimo_valor"], x["maximo"],
             x["tendencia"]] for x in d["ejercicios"]], {3: FORMATO_FECHA, 5: FORMATO_FECHA})

    h = libro.create_sheet("Series")
    _tabla(h, SERIES_ENCABEZADOS, [_fila_de_serie(x) for x in registros],
           {0: FORMATO_FECHA, 1: FORMATO_HORA, 15: FORMATO_DECIMAL, 16: FORMATO_DECIMAL})

    h = libro.create_sheet("Sugerencias")
    _tabla(h, ["Ejercicio", "Sugerencia", "Repeticiones por serie (últimas sesiones)", "Sesiones consideradas", "Última sesión", "Detalle"],
           [[s["nombre"], ACCIONES[s["accion"]], s["promedio"], s["sesiones"], s["ultima"], s["texto"]] for s in d["sugerencias"]],
           {4: FORMATO_FECHA}, anchos={5: 90})
    nota = len(d["sugerencias"]) + 3
    _escribir(h, nota, 1, d["nota_sugerencias"]).alignment = Alignment(wrap_text=False)

    h = libro.create_sheet("Observaciones")
    _tabla(h, ["Fecha", "Observación del profesional"], [[formato.a_fecha(o["fecha"]), o["texto"]] for o in d["observaciones"]],
           {0: FORMATO_FECHA}, anchos={1: 100})
    for i in range(2, len(d["observaciones"]) + 2):          # solo las filas que existen: recorrer una hoja vacia crea una fila fantasma
        h.cell(row=i, column=2).alignment = Alignment(wrap_text=True, vertical="top")

    libro.properties.creator, libro.properties.title = f"{MARCA} · {d['profesional']}", f"Datos de {p['nombre']} (confidencial)"
    return _bytes(libro)


def grupo(filas, resumen, profesional, generado_en):
    """Bytes del .xlsx con todos los pacientes de un kinesiologo. ``filas``: ``services/panel_kine.filas``."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resumen"
    _pares(hoja, [("Panel de pacientes", MARCA, None), (None, None), ("Aviso", CONFIDENCIAL), ("Profesional", profesional),
                  ("Generado", formato.a_datetime_local(generado_en).replace(tzinfo=None), "dd-mm-yyyy hh:mm"), (None, None),
                  ("Pacientes", resumen["pacientes"]), ("Necesitan atención", resumen["atencion"]), ("Para revisar", resumen["revisar"]),
                  ("Al día", resumen["al_dia"]), ("Sin datos", resumen["sin_datos"]),
                  ("Sugerencias de progresión", resumen["sugerencias"]), (None, None),
                  ("Nota", "El nivel ordena a quién mirar primero; no es un diagnóstico. Atención: sin actividad por encima del umbral o "
                           "calidad bajando. Revisar: entrena menos que antes, solo entrena cuando viene al centro o tiene ejercicios de fuerza por ajustar. Los criterios son "
                           "provisionales hasta que el cliente los confirme.")])
    h = libro.create_sheet("Pacientes")
    _tabla(h, ["Paciente", "N.º", "Edad", "Nivel", "Por qué", "Adherencia", "Días sin actividad", "Última actividad",
               "Días con actividad esta semana", "Series (últimas 8 semanas)", "Calidad (últimas 4 semanas)", "Tendencia del volumen",
               "Tendencia de la calidad", "Ejercicios de fuerza por ajustar", "Días en casa (últimas 4 semanas)",
               "Días presenciales (últimas 4 semanas)", "Solo entrena cuando viene al centro"],
           [[f["nombre"], f["id"], f["edad"], NIVELES[f["nivel"]], "; ".join(f["motivos"]),
             ESTADOS.get((f["adherencia"] or {}).get("estado"), "—"), (f["adherencia"] or {}).get("dias_sin_actividad"),
             f["ultima_actividad"], f["sesiones_semana"], f["series_ventana"], f["calidad_reciente"],
             TENDENCIAS[f["tendencia_volumen"]], TENDENCIAS[f["tendencia_calidad"]], len(f["sugerencias"]), f["lugares"]["casa"],
             f["lugares"]["presencial"], "Sí" if f["lugares"]["solo_presencial"] else "No"] for f in filas],
           {7: FORMATO_FECHA, 10: FORMATO_PORCENTAJE}, anchos={4: 60})
    h = libro.create_sheet("Por semana")
    _tabla(h, ["Paciente", "N.º", "Semana desde", "Semana hasta", "Estado", "Días con actividad", "Días en casa", "Días presenciales", "Series",
               "Ejercicios distintos", "Repeticiones", "Segundos", "Declaradas", "Calidad (repeticiones sin alertas)"],
           [[f["nombre"], f["id"], s["desde"], s["hasta"], "En curso" if s["en_curso"] else "Cerrada", s["sesiones"], s["dias_casa"],
             s["dias_presencial"], s["series"], s["ejercicios"], s["repeticiones"], s["segundos"], s["declaradas"], s["calidad"]]
            for f in filas for s in f["semanas"]],
           {2: FORMATO_FECHA, 3: FORMATO_FECHA, 13: FORMATO_PORCENTAJE})
    h = libro.create_sheet("Sugerencias")
    _tabla(h, ["Paciente", "N.º", "Ejercicio", "Sugerencia", "Repeticiones por serie", "Detalle"],
           [[f["nombre"], f["id"], s["nombre"], ACCIONES[s["accion"]], s["promedio"], s["texto"]] for f in filas for s in f["sugerencias"]],
           anchos={5: 90})
    libro.properties.creator, libro.properties.title = f"{MARCA} · {profesional}", "Panel de pacientes (confidencial)"
    return _bytes(libro)


def _bytes(libro):
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def nombre_de_archivo_paciente(id_paciente, generado_en):
    """Sin el nombre de la persona: los nombres de archivo quedan en historiales y carpetas de descargas."""
    return f"datos-paciente-{id_paciente}-{generado_en.strftime('%Y%m%d')}.xlsx"


def nombre_de_archivo_grupo(generado_en):
    return f"panel-pacientes-{generado_en.strftime('%Y%m%d')}.xlsx"
