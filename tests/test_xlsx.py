"""Excel de los datos de un paciente y del grupo: lo que se escribe, como se escribe y que nada se ejecute al abrirlo."""

import zipfile
from datetime import datetime, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.services import panel_kine, reporte
from app.utils import formato, xlsx_reporte
from tests.test_panel import HOY, dias, estado, paciente, reg

AHORA = datetime(2026, 11, 11, 15, 30, tzinfo=formato.ZONA)
PACIENTE = {"id_paciente": 7, "nombre_completo": "Ana Pérez", "fecha_nacimiento": "1950-05-05", "genero": "femenino", "peso": 68, "estatura": 1.6}
OBS = [{"fecha": "2026-11-10", "texto": "=HYPERLINK(\"http://malo.example\",\"clic\")"}, {"fecha": "2026-11-09", "texto": "Mejor equilibrio"}]


def libro(contenido):
    return load_workbook(BytesIO(contenido))


def datos(registros, observaciones=OBS):
    return reporte.armar(PACIENTE, "Ninguna", "Kine Prueba", None, None, registros, observaciones, AHORA)


def filas(hoja):
    return [list(f) for f in hoja.iter_rows(values_only=True)]


# ----------------------------------------------------------------------------------------------- un paciente
def test_el_libro_del_paciente_trae_seis_hojas_en_orden():
    wb = libro(xlsx_reporte.paciente(datos(dias(10, 12)), dias(10, 12)))
    assert wb.sheetnames == ["Resumen", "Por semana", "Por ejercicio", "Series", "Sugerencias", "Observaciones"]


def test_el_resumen_se_identifica_y_avisa_que_es_confidencial():
    texto = " ".join(str(c) for f in filas(libro(xlsx_reporte.paciente(datos([]), [])).active) for c in f if c)
    assert "Ana Pérez" in texto and "confidencial" in texto and "Kine Prueba" in texto and "Sin cápsula vigente" in texto
    assert "Sin repeticiones contadas" in texto                                  # lo que falta se dice, no se inventa


def test_las_series_van_como_numeros_y_fechas_no_como_texto():
    wb = libro(xlsx_reporte.paciente(datos(dias(10, 12)), dias(10, 12)))
    hoja = wb["Series"]
    cabecera, primera = filas(hoja)[0], filas(hoja)[1]
    assert cabecera[:3] == ["Fecha", "Hora", "Ejercicio"] and len(filas(hoja)) == 3
    assert isinstance(primera[0], datetime) and primera[0].date() == HOY - timedelta(days=1)    # openpyxl lee las fechas como datetime
    assert primera[5] == 10 and isinstance(primera[5], int) and primera[2] == "Sentarse y pararse" and primera[9] == "camara"
    assert hoja["A2"].number_format == "dd-mm-yyyy" and hoja["B2"].number_format == "hh:mm"
    assert hoja.freeze_panes == "A2" and hoja.auto_filter.ref == "A1:R3"


def test_cada_serie_dice_donde_se_hizo_y_cada_semana_cuenta_los_dias_en_casa_y_presenciales():
    registros = [reg(dias_atras=2, modo="autoguiado"), reg(dias_atras=1, modo="supervisado")]
    wb = libro(xlsx_reporte.paciente(datos(registros), registros))
    series = filas(wb["Series"])
    assert series[0][10:12] == ["Modo", "Dónde"] and [f[11] for f in series[1:]] == ["En casa", "Presencial"]
    semana = filas(wb["Por semana"])
    assert semana[0][3:6] == ["Días con actividad", "Días en casa", "Días presenciales"] and semana[-1][3:6] == [2, 1, 1]
    resumen = " ".join(str(c) for f in filas(wb["Resumen"]) for c in f if c)
    assert "de ellos, en casa" in resumen and "1 días en casa y 1 presenciales" in resumen


def test_la_hora_es_la_de_chile_y_no_lleva_zona():
    # las 10:00 de Chile (UTC-3) se guardan como 13:00 UTC y deben volver como 10:00
    (fila,) = filas(libro(xlsx_reporte.paciente(datos([reg()]), [reg()]))["Series"])[1:]
    assert fila[1].hour == 10 and fila[1].minute == 0


def test_la_calidad_va_como_fraccion_con_formato_de_porcentaje():
    registros = [reg(dias_atras=0, repeticiones=10, alertas=2)]
    hoja = libro(xlsx_reporte.paciente(datos(registros), registros))["Por semana"]
    ultima = filas(hoja)[-1]
    assert ultima[11] == pytest.approx(0.8) and hoja.cell(row=9, column=12).number_format == "0%" and ultima[2] == "En curso"
    assert len(filas(hoja)) == 9                                                   # encabezado + 8 semanas


def test_un_texto_que_empieza_con_igual_se_guarda_como_texto_y_nunca_como_formula():
    contenido = xlsx_reporte.paciente(datos([]), [])
    wb = libro(contenido)
    celda = wb["Observaciones"]["B2"]
    assert celda.data_type == "s" and celda.value.startswith("=HYPERLINK(")
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        for nombre in z.namelist():
            if nombre.startswith("xl/worksheets/"):
                assert b"<f>" not in z.read(nombre), nombre                      # ninguna celda del libro es una formula


def test_un_nombre_con_formula_tampoco_se_ejecuta():
    d = datos([])
    d["paciente"]["nombre"] = "=1+1"
    wb = libro(xlsx_reporte.paciente(d, []))
    assert [c for f in wb["Resumen"].iter_rows() for c in f if c.value == "=1+1"][0].data_type == "s"


def test_las_sugerencias_salen_con_su_detalle_y_la_nota():
    registros = dias(16, 16)
    hoja = libro(xlsx_reporte.paciente(datos(registros), registros))["Sugerencias"]
    f = filas(hoja)
    assert f[1][:2] == ["Sentarse y pararse", "Subir la exigencia"] and f[1][2] == 16 and "decide el kinesiólogo" in str(f[3][0])


def test_el_nombre_del_archivo_no_lleva_el_nombre_de_la_persona():
    assert xlsx_reporte.nombre_de_archivo_paciente(7, AHORA) == "datos-paciente-7-20261111.xlsx"
    assert xlsx_reporte.nombre_de_archivo_grupo(AHORA) == "panel-pacientes-20261111.xlsx"


def test_sin_datos_el_libro_se_genera_igual_con_las_hojas_vacias():
    wb = libro(xlsx_reporte.paciente(datos([], []), []))
    assert len(filas(wb["Series"])) == 1 and len(filas(wb["Observaciones"])) == 1 and len(filas(wb["Por semana"])) == 9


# ----------------------------------------------------------------------------------------------- el grupo
def grupo_de_prueba():
    pacientes = [paciente(1, "Ana"), paciente(2, "=cmd|' /C calc'!A0")]
    registros = {1: dias(16, 16), 2: [reg(dias_atras=40, paciente=2)]}
    estados = {1: estado("al_dia"), 2: estado("abandono", 40)}
    f = panel_kine.filas(pacientes, registros, estados, HOY)
    return f, panel_kine.resumen_del_grupo(f)


def test_el_libro_del_grupo_trae_una_fila_por_paciente_y_otra_por_paciente_y_semana():
    f, resumen = grupo_de_prueba()
    wb = libro(xlsx_reporte.grupo(f, resumen, "Kine Prueba", AHORA))
    assert wb.sheetnames == ["Resumen", "Pacientes", "Por semana", "Sugerencias"]
    pac = filas(wb["Pacientes"])
    assert len(pac) == 3 and pac[1][3] == "Atención" and pac[1][4] == "Sin actividad hace 40 días" and pac[2][3] == "Revisar"
    assert len(filas(wb["Por semana"])) == 1 + 2 * 8 and len(filas(wb["Sugerencias"])) == 2


def test_el_libro_del_grupo_trae_el_lugar_de_entrenamiento_y_la_marca_de_solo_en_el_centro():
    pacientes = [paciente(1, "Ana"), paciente(2, "Beto")]
    registros = {1: [reg(dias_atras=d, modo="supervisado") for d in (20, 13, 6)], 2: [reg(dias_atras=d) for d in (20, 13, 6)]}
    f = panel_kine.filas(pacientes, registros, {1: estado("al_dia"), 2: estado("al_dia")}, HOY)
    wb = libro(xlsx_reporte.grupo(f, panel_kine.resumen_del_grupo(f), "Kine Prueba", AHORA))
    pac = {fila[0]: fila for fila in wb["Pacientes"].iter_rows(min_row=2, values_only=True)}
    assert pac["Ana"][-3:] == (0, 3, "Sí") and pac["Beto"][-3:] == (3, 0, "No")
    semanal = filas(wb["Por semana"])
    assert semanal[0][5:8] == ["Días con actividad", "Días en casa", "Días presenciales"]


def test_el_libro_del_grupo_tampoco_ejecuta_formulas_de_los_nombres():
    f, resumen = grupo_de_prueba()
    contenido = xlsx_reporte.grupo(f, resumen, "Kine Prueba", AHORA)
    with zipfile.ZipFile(BytesIO(contenido)) as z:
        assert all(b"<f>" not in z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/"))


def test_un_grupo_sin_pacientes_genera_un_libro_valido():
    wb = libro(xlsx_reporte.grupo([], panel_kine.resumen_del_grupo([]), "Kine Prueba", AHORA))
    assert len(filas(wb["Pacientes"])) == 1
