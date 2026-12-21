"""Panel de rendimiento: la pantalla del kinesiologo, los dos Excel, las secciones nuevas de la ficha y la lectura por paginas."""

import zipfile
from datetime import datetime, time, timedelta
from io import BytesIO

from openpyxl import load_workbook

from app.repositories import registros as repo_registros
from app.utils import formato
from tests.conftest import KINE_A, datos_de_pagina, texto

PANEL, XLSX_GRUPO, XLSX_PACIENTE, EVOLUCION = "/panel", "/panel/datos.xlsx", "/paciente/1/datos.xlsx", "/paciente/1?pestana=evolucion"


def serie(fake_db, dias_atras, repeticiones=10, paciente=1, ejercicio=9, bruscos=0, **extra):
    """Una serie guardada al mediodia (hora de Chile) de hace ``dias_atras`` dias."""
    fin = datetime.combine(formato.hoy() - timedelta(days=dias_atras), time(12, 0), tzinfo=formato.ZONA)
    fake_db.rows("Registros").append({
        "id": 3000 + len(fake_db.rows("Registros")), "fk_id_paciente": paciente, "fk_id_ejercicio": ejercicio, "medicion": "camara",
        "repeticiones": repeticiones, "movimientos_bruscos": bruscos, "repeticiones_incompletas": 0, "alertas_asimetria": 0,
        "finalizado_en": fin.isoformat(), "iniciado_en": fin.isoformat(), "detalle": {}, "modo": "autoguiado", **extra})


def libro(respuesta):
    return load_workbook(BytesIO(respuesta.data))


# --------------------------------------------------------------------------------------------- la pantalla
def test_el_panel_lista_solo_los_pacientes_del_kinesiologo(kine_a, kine_b):
    nombres = [f["nombre"] for f in datos_de_pagina(kine_a.get(PANEL))["props"]["filas"]]
    assert sorted(nombres) == ["José Pérez", "María González"]
    assert [f["nombre"] for f in datos_de_pagina(kine_b.get(PANEL))["props"]["filas"]] == ["Pedro Ajeno"]


def test_quien_dejo_de_venir_aparece_primero_y_con_su_motivo(kine_a, fake_db):
    for dias in (1, 2, 3):
        serie(fake_db, dias, paciente=1)
    serie(fake_db, 40, paciente=2)
    from tests.test_adherencia import asignar
    asignar(fake_db, 60)
    fake_db.rows("AsignacionesCapsula")[0]["fk_id_paciente"] = 2
    filas = datos_de_pagina(kine_a.get(PANEL))["props"]["filas"]
    assert [(f["nombre"], f["nivel"]) for f in filas] == [("José Pérez", "atencion"), ("María González", "al_dia")]
    assert filas[0]["motivos"] == ["Sin actividad hace 40 días"]
    t = texto(kine_a.get(PANEL))
    assert "Sin actividad hace 40 días" in t and "Necesitan atención" in t and "Descargar todo (Excel)" in t


def test_a_la_pantalla_no_llegan_las_semanas_completas_ni_el_texto_de_cada_sugerencia(kine_a, fake_db):
    for dias in (1, 2):
        serie(fake_db, dias, repeticiones=16)
    (fila,) = [f for f in datos_de_pagina(kine_a.get(PANEL))["props"]["filas"] if f["id"] == 1]
    assert "semanas" not in fila and fila["sugerencias"] == [{"nombre": "Sentadilla", "accion": "subir", "titulo": "Subir la exigencia"}]
    assert len(fila["mini"]["barras"]) == 8


def test_el_panel_dice_que_el_nivel_es_una_ayuda_y_que_los_criterios_son_provisionales(kine_a):
    t = texto(kine_a.get(PANEL))
    assert "no es un diagnóstico" in t and "provisionales" in t


def test_sin_pacientes_el_panel_invita_a_registrar_el_primero(kine_a, fake_db):
    fake_db.rows("Pacientes")[:] = [p for p in fake_db.rows("Pacientes") if p["fk_id_kinesiologo"] != KINE_A]
    t = texto(kine_a.get(PANEL))
    assert "Aún no tienes pacientes" in t and "Descargar todo" not in t


def test_el_panel_es_solo_del_kinesiologo(login_as, client):
    assert login_as("admin").get(PANEL).status_code == 403
    assert login_as("paciente").get(PANEL).status_code == 302
    r = client.get(PANEL)
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_el_menu_del_kinesiologo_trae_el_panel_y_el_del_administrador_no(kine_a, admin):
    def navegacion(cliente, url):
        return [i["etiqueta"] for i in datos_de_pagina(cliente.get(url))["global"]["nav"]]
    assert "Panel" in navegacion(kine_a, "/kinesiologo_main") and "Panel" not in navegacion(admin, "/admin")


def test_si_la_base_falla_el_panel_lo_dice_y_ofrece_reintentar(kine_a, monkeypatch):
    from app.repositories import get_repo
    monkeypatch.setattr(type(get_repo()), "listar_pacientes_de", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("base caida")))
    r = kine_a.get(PANEL)
    assert r.status_code == 500 and "No pudimos cargar el panel" in texto(r) and "Reintentar" in texto(r)


# --------------------------------------------------------------------------------------------- Excel del grupo
def test_el_excel_del_grupo_se_baja_como_archivo_sin_cache_y_sin_nombres_en_el_archivo(kine_a):
    r = kine_a.get(XLSX_GRUPO)
    assert r.status_code == 200 and r.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    cabecera = r.headers["Content-Disposition"]
    assert cabecera.startswith("attachment;") and f"panel-pacientes-{formato.ahora().strftime('%Y%m%d')}.xlsx" in cabecera
    assert "no-store" in r.headers["Cache-Control"] and "private" in r.headers["Cache-Control"]
    assert "María" not in cabecera and libro(r).sheetnames == ["Resumen", "Pacientes", "Por semana", "Sugerencias"]


def test_el_excel_del_grupo_trae_solo_los_pacientes_del_kinesiologo(kine_a, kine_b):
    nombres = [f[0] for f in libro(kine_a.get(XLSX_GRUPO))["Pacientes"].iter_rows(min_row=2, values_only=True)]
    assert sorted(nombres) == ["José Pérez", "María González"] and "Pedro Ajeno" not in nombres
    assert [f[0] for f in libro(kine_b.get(XLSX_GRUPO))["Pacientes"].iter_rows(min_row=2, values_only=True)] == ["Pedro Ajeno"]


def test_el_excel_del_grupo_queda_en_la_auditoria_y_es_solo_del_kinesiologo(kine_a, login_as, client, fake_db):
    kine_a.get(XLSX_GRUPO)
    (e,) = [a for a in fake_db.rows("Auditoria") if a["accion"] == "panel.datos_xlsx"]
    assert e["usuario_id"] == KINE_A and e["resultado"] == "ok"
    assert login_as("admin").get(XLSX_GRUPO).status_code == 403 and login_as("paciente").get(XLSX_GRUPO).status_code == 302
    assert client.get(XLSX_GRUPO).status_code == 302


# --------------------------------------------------------------------------------------------- Excel de un paciente
def test_el_excel_del_paciente_se_baja_como_archivo_y_trae_sus_series(kine_a, fake_db):
    serie(fake_db, 2, 9)
    serie(fake_db, 1, 11)
    r = kine_a.get(XLSX_PACIENTE)
    assert r.status_code == 200 and f"datos-paciente-1-{formato.ahora().strftime('%Y%m%d')}.xlsx" in r.headers["Content-Disposition"]
    assert "no-store" in r.headers["Cache-Control"]
    filas = list(libro(r)["Series"].iter_rows(min_row=2, values_only=True))
    assert [f[5] for f in filas] == [9, 11] and filas[0][2] == "Sentadilla"


def test_el_excel_del_paciente_es_solo_de_su_kinesiologo_y_queda_en_la_auditoria(kine_a, login_as, client, fake_db):
    assert login_as("kineb").get(XLSX_PACIENTE).status_code == 403
    assert login_as("paciente").get(XLSX_PACIENTE).status_code == 302
    assert login_as("admin").get(XLSX_PACIENTE).status_code == 403
    assert client.get(XLSX_PACIENTE).status_code == 302
    assert kine_a.get("/paciente/9999/datos.xlsx").status_code in (403, 404)
    kine_a.get(XLSX_PACIENTE)
    (e,) = [a for a in fake_db.rows("Auditoria") if a["accion"] == "seguimiento.datos_xlsx" and a["usuario_id"] == KINE_A and a["resultado"] == "ok"]
    assert e["paciente_id"] == 1


def test_el_excel_no_ejecuta_una_observacion_que_empieza_con_igual(kine_a):
    kine_a.post("/paciente/1/observaciones", data={"texto": "=2+2"})
    r = kine_a.get(XLSX_PACIENTE)
    celda = libro(r)["Observaciones"]["B2"]
    assert celda.value == "=2+2" and celda.data_type == "s"
    with zipfile.ZipFile(BytesIO(r.data)) as z:
        assert all(b"<f>" not in z.read(n) for n in z.namelist() if n.startswith("xl/worksheets/"))


# --------------------------------------------------------------------------------------------- la ficha
def test_la_evolucion_muestra_el_rendimiento_general_y_el_boton_de_excel(kine_a, fake_db):
    for dias in (10, 9, 3, 2):
        serie(fake_db, dias, 12)
    t = texto(kine_a.get(EVOLUCION))
    assert "Rendimiento general" in t and "Repeticiones por semana" in t and "Descargar datos (Excel)" in t
    assert "gt-barras__barra" in t and t.count("<rect") >= 8                       # una barra por semana
    assert "días con actividad" in t.lower() or "día con actividad" in t.lower() or "4 días" in t


def test_sin_resultados_el_rendimiento_lo_dice_en_simple_y_no_inventa_graficos(kine_a):
    t = texto(kine_a.get(EVOLUCION))
    assert "Aún no hay resultados guardados de María González" in t and "gt-barras__barra" not in t


def test_con_dos_sesiones_por_encima_de_15_se_sugiere_subir_y_se_dice_que_decide_el_kinesiologo(kine_a, fake_db):
    for dias in (2, 1):
        serie(fake_db, dias, 16)
    t = texto(kine_a.get(EVOLUCION))
    assert "Sugerencias de progresión" in t and "Subir la exigencia: Sentadilla" in t and "decide el kinesiólogo" in t


def test_sin_nada_que_ajustar_una_linea_explica_que_mira_el_sistema(kine_a, fake_db):
    serie(fake_db, 1, 10)
    t = texto(kine_a.get(EVOLUCION))
    assert "Sin sugerencias de progresión por ahora" in t and "Subir la exigencia" not in t


# --------------------------------------------------------------------------------------------- lectura por paginas
def test_una_lectura_larga_se_pide_por_paginas_y_no_pierde_las_series_mas_recientes(fake_db, monkeypatch):
    from app.repositories import Repositorio
    monkeypatch.setattr(repo_registros, "PAGINA", 10)                              # la base entrega a lo mas PAGINA filas por respuesta
    for i in range(25):
        serie(fake_db, 30 - i, 5 + i)
    repo = Repositorio(fake_db)
    todas = repo.listar_registros_para_evolucion(1)
    assert [r["repeticiones"] for r in todas] == list(range(5, 30))                 # las 25, de la mas antigua a la mas reciente
    assert len(repo.listar_registros_para_evolucion(1, limite=12)) == 12


def test_las_series_de_varios_pacientes_se_piden_desde_una_fecha_y_solo_de_esos_pacientes(fake_db, monkeypatch):
    from app.repositories import Repositorio
    monkeypatch.setattr(repo_registros, "PAGINA", 4)
    for dias in (50, 20, 10, 5, 3, 1):
        serie(fake_db, dias, paciente=1)
    serie(fake_db, 2, paciente=2)
    serie(fake_db, 2, paciente=3)                                                   # ajeno
    desde = datetime.combine(formato.hoy() - timedelta(days=30), time.min, tzinfo=formato.ZONA).isoformat()
    filas = Repositorio(fake_db).listar_registros_recientes_de([1, 2], desde)
    assert sorted({f["fk_id_paciente"] for f in filas}) == [1, 2] and len(filas) == 6 and Repositorio(fake_db).listar_registros_recientes_de([], desde) == []


# --------------------------------------------------------------------------------------------- en casa o presencial
def test_la_evolucion_separa_lo_hecho_en_casa_de_lo_presencial_con_grafico_tabla_y_aviso(kine_a, fake_db):
    for dias in (20, 13, 6):
        serie(fake_db, dias, modo="supervisado")
    t = texto(kine_a.get(EVOLUCION))
    assert "0 en casa y 3 presenciales" in t and "Días con actividad, en casa y presencial" in t
    assert "<th scope=\"col\">En casa</th>" in t and "<th scope=\"col\">Presencial</th>" in t
    assert "gt-barras__lugar--presencial" in t and "gt-barras__lugar--casa" not in t.split('class="gt-leyenda"')[0]      # sin dias en casa no hay segmento de casa
    assert "Solo entrena cuando viene al centro" in t and "es para preguntarle" in t


def test_quien_entrena_en_casa_no_recibe_el_aviso_y_el_grafico_trae_los_dos_segmentos(kine_a, fake_db):
    serie(fake_db, 9, modo="supervisado")
    for dias in (6, 2, 1):
        serie(fake_db, dias, modo="autoguiado")
    t = texto(kine_a.get(EVOLUCION))
    assert "Solo entrena cuando viene al centro" not in t and "3 en casa y 1 presenciales" in t
    assert "gt-barras__lugar--casa" in t and "gt-barras__lugar--presencial" in t


def test_la_pantalla_recibe_los_dias_de_casa_y_presenciales_de_cada_paciente(kine_a, fake_db):
    for dias in (20, 13, 6):
        serie(fake_db, dias, paciente=2, modo="supervisado")
    serie(fake_db, 2, paciente=1, modo="autoguiado")
    por_id = {f["id"]: f for f in datos_de_pagina(kine_a.get(PANEL))["props"]["filas"]}
    assert por_id[2]["lugares"] == {"semanas": 4, "casa": 0, "presencial": 3, "solo_presencial": True}
    assert por_id[1]["lugares"] == {"semanas": 4, "casa": 1, "presencial": 0, "solo_presencial": False}
    assert por_id[2]["nivel"] == "revisar" and any("viene al centro" in m for m in por_id[2]["motivos"])
    t = texto(kine_a.get(PANEL))
    assert "Casa · Presencial" in t and "Solo entrena cuando viene al centro" in t


def test_el_historial_dice_donde_se_hizo_cada_serie(kine_a, fake_db):
    serie(fake_db, 3, modo="autoguiado")
    serie(fake_db, 2, modo="supervisado")
    t = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert "Dónde" in t and "En casa" in t and "Presencial" in t
    assert [f["lugar"] for f in datos_de_pagina(kine_a.get("/paciente/1?pestana=historial"))["props"]["historial"]["filas"]] == ["presencial", "casa"]
