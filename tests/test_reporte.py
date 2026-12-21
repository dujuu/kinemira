"""HU-26: reporte de progreso en PDF. Contenido (se lee el PDF generado), a quien identifica y quien puede descargarlo."""

from datetime import datetime, timedelta, timezone
from io import BytesIO

from pypdf import PdfReader

from app.services import reporte
from app.utils import formato
from tests.conftest import KINE_A
from tests.test_adherencia import asignar, serie_hecha
from tests.test_programa import con_capsulas, dia, guardar  # noqa: F401  (fixture y ayudas del programa)
from tests.test_seguimiento import registro

URL = "/paciente/1/reporte.pdf"


def paginas(respuesta):
    """Texto de cada pagina con los saltos de linea del ajuste al ancho convertidos en espacios."""
    return [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(respuesta.data)).pages]


def pdf_texto(respuesta):
    return " ".join(paginas(respuesta))


# ------------------------------------------------------------------------------------------- el documento
def test_se_descarga_como_pdf_adjunto_sin_cache_y_sin_el_nombre_en_el_archivo(kine_a):
    r = kine_a.get(URL)
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")
    cabecera = r.headers["Content-Disposition"]
    assert cabecera.startswith("attachment;") and f"reporte-progreso-paciente-1-{formato.ahora().strftime('%Y%m%d')}.pdf" in cabecera
    assert "no-store" in r.headers["Cache-Control"] and "private" in r.headers["Cache-Control"]


def test_identifica_al_paciente_al_profesional_y_la_fecha_de_generacion(kine_a, fake_db):
    t = pdf_texto(kine_a.get(URL))
    paciente = fake_db.rows("Pacientes")[0]
    assert paciente["nombre_completo"] in t and "Profesional a cargo" in t and "Reporte generado" in t
    assert formato.ahora().strftime("%Y") in t and "Documento confidencial" in t and "datos de salud" in t


def test_cada_pagina_dice_a_quien_pertenece_y_cuando_se_genero(kine_a, fake_db):
    for dias in range(1, 60):                       # historial largo: el reporte ocupa varias paginas
        registro(fake_db, dias, 8 + dias % 5)
    pags = paginas(kine_a.get(URL))
    assert len(pags) > 1
    nombre = fake_db.rows("Pacientes")[0]["nombre_completo"]
    assert all("Documento confidencial" in p and nombre[:40] in p and "Generado el" in p for p in pags)


def test_incluye_el_historial_de_sesiones_y_las_metricas(kine_a, fake_db):
    registro(fake_db, 6, 5)
    registro(fake_db, 3, 7, bruscos=1)
    registro(fake_db, 1, 12)
    t = pdf_texto(kine_a.get(URL))
    assert "Historial de sesiones" in t and "Total de series: 3" in t
    assert "Evolución por ejercicio" in t and "repeticiones" in t and "Mejoró respecto de las sesiones anteriores" in t


def test_con_pocas_sesiones_el_reporte_no_inventa_una_tendencia(kine_a, fake_db):
    registro(fake_db, 3, 5)
    registro(fake_db, 1, 9)
    t = pdf_texto(kine_a.get(URL))
    assert "Pocas sesiones para comparar" in t and "Mejoró" not in t and "Bajó" not in t


def test_incluye_la_adherencia_y_el_aviso_de_abandono(kine_a, fake_db):
    asignar(fake_db, 21)
    serie_hecha(fake_db, 10)
    t = pdf_texto(kine_a.get(URL))
    assert "Plan de ejercicios y adherencia" in t and "Última actividad" in t and "10 días sin actividad" in t


def test_incluye_las_observaciones_fechadas(kine_a):
    kine_a.post("/paciente/1/observaciones", data={"texto": "Camina con más seguridad."})
    assert "Camina con más seguridad." in pdf_texto(kine_a.get(URL))


def test_un_paciente_sin_datos_da_un_reporte_valido_que_lo_dice(kine_a):
    t = pdf_texto(kine_a.get(URL))
    for frase in ("no tiene una cápsula vigente", "Aún no hay resultados medidos", "aún no ha guardado ejercicios",
                  "No hay observaciones registradas"):
        assert frase in t


def test_el_texto_de_la_base_no_rompe_ni_ejecuta_marcado_en_el_pdf(kine_a, fake_db):
    fake_db.rows("Pacientes")[0]["nombre_completo"] = "Ana <b>&</b> <font size=99>Pérez"
    kine_a.post("/paciente/1/observaciones", data={"texto": "<para>&amp; texto</para>"})
    r = kine_a.get(URL)
    t = pdf_texto(r)
    assert r.status_code == 200 and "Ana <b>&</b> <font size=99>Pérez" in t and "<para>&amp; texto</para>" in t


def test_los_acentos_y_la_enie_salen_bien(kine_a, fake_db):
    fake_db.rows("Pacientes")[0]["nombre_completo"] = "Begoña Muñoz Ñancupil"
    assert "Begoña Muñoz Ñancupil" in pdf_texto(kine_a.get(URL))


# ------------------------------------------------------------------------------------------- quien puede
def test_solo_el_kinesiologo_a_cargo_puede_descargarlo(login_as, fake_db):
    assert login_as("kineb").get(URL).status_code == 403          # otro kinesiologo
    assert login_as("paciente").get(URL).status_code == 302       # el propio paciente: sin sesion en la zona del personal, va al login
    assert login_as("admin").get(URL).status_code == 403          # ni el administrador


def test_sin_sesion_no_se_descarga(client):
    r = client.get(URL)
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_un_paciente_que_no_existe_da_404(kine_a):
    assert kine_a.get("/paciente/9999/reporte.pdf").status_code in (403, 404)


def test_la_descarga_queda_en_la_auditoria(kine_a, fake_db):
    kine_a.get(URL)
    eventos = [a for a in fake_db.rows("Auditoria") if a["accion"] == "seguimiento.reporte_pdf"]
    assert len(eventos) == 1 and eventos[0]["paciente_id"] == 1 and eventos[0]["usuario_id"] == KINE_A
    assert eventos[0]["resultado"] == "ok" and "pdf" in eventos[0]["ruta"]


def test_la_descarga_tiene_un_limite_de_peticiones(app, kine_a):
    app.config["RATELIMIT_ENABLED"] = True
    from app.extensions import limiter
    limiter.enabled = True
    app.config["LIMITE_REPORTE"] = "2 per hour"
    try:
        codigos = [kine_a.get(URL).status_code for _ in range(3)]
    finally:
        limiter.enabled = False
    assert codigos == [200, 200, 429]


def test_si_falla_la_lectura_no_se_entrega_un_documento_a_medias(kine_a, monkeypatch):
    monkeypatch.setattr(reporte, "armar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = kine_a.get(URL)
    assert r.status_code == 302 and r.headers["Location"].endswith("pestana=evolucion")


def test_la_pestana_ofrece_el_boton_de_descarga(kine_a):
    from tests.conftest import texto
    assert "Descargar reporte (PDF)" in texto(kine_a.get("/paciente/1?pestana=evolucion"))


# ------------------------------------------------------------------------------------------- reglas puras
def test_el_nombre_del_archivo_no_lleva_el_nombre_de_la_persona():
    nombre = reporte.nombre_de_archivo(12, datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert nombre == "reporte-progreso-paciente-12-20261201.pdf"


def test_por_dia_agrupa_y_ordena_del_mas_reciente_al_mas_antiguo():
    def r(atras, rep, med="camara", ej="A"):
        fin = datetime.now(timezone.utc) - timedelta(days=atras, hours=1)
        return {"finalizado_en": fin.isoformat(), "medicion": med, "repeticiones": rep, "duracion": 30, "Ejercicios": {"nombre": ej},
                "movimientos_bruscos": 1 if rep else 0, "detalle": {}}
    dias = reporte.por_dia([r(2, 5), r(2, 4, ej="B"), r(1, 0, med="tiempo"), r(1, 0, med="declarada", ej="C")])
    assert [d["series"] for d in dias] == [2, 2] and dias[0]["fecha"] > dias[1]["fecha"]
    assert dias[1]["repeticiones"] == 9 and dias[1]["ejercicios"] == ["A", "B"] and dias[1]["alertas"] == 2
    assert dias[0]["segundos"] == 30 and dias[0]["declaradas"] == 1


# ------------------------------------------------------------------------------------------- rendimiento y sugerencias
def test_el_pdf_incluye_el_rendimiento_semana_a_semana_con_su_grafico_y_su_tabla(kine_a, fake_db):
    for dias in (22, 15, 8, 1):
        registro(fake_db, dias, 10)
    t = pdf_texto(kine_a.get(URL))
    assert "Rendimiento semana a semana" in t and "Repeticiones por semana (* semana en curso)" in t
    assert "En casa" in t and "Presencial" in t and "(en curso)" in t and "salieron sin alertas" in t


def test_sin_resultados_el_rendimiento_del_pdf_lo_dice(kine_a):
    assert "Aún no hay resultados guardados." in pdf_texto(kine_a.get(URL))


def test_el_pdf_trae_las_sugerencias_de_progresion_y_dice_que_decide_el_kinesiologo(kine_a, fake_db):
    registro(fake_db, 2, 16)
    registro(fake_db, 1, 17)
    t = pdf_texto(kine_a.get(URL))
    assert "Sugerencias de progresión" in t and "Subir la exigencia" in t and "decide el kinesiólogo" in t


def test_sin_sugerencias_el_pdf_no_abre_esa_seccion(kine_a, fake_db):
    registro(fake_db, 1, 10)
    assert "Sugerencias de progresión" not in pdf_texto(kine_a.get(URL))


def test_el_pdf_separa_lo_hecho_en_casa_de_lo_presencial_y_senala_a_quien_solo_entrena_en_el_centro(kine_a, fake_db):
    for dias in (20, 13, 6):
        registro(fake_db, dias, 10, modo="supervisado")
    t = pdf_texto(kine_a.get(URL))
    assert "0 en casa y 3 presenciales" in t and "Solo entrena cuando viene al centro" in t and "ninguno en casa" in t


def test_si_entrena_en_casa_el_pdf_no_lo_senala(kine_a, fake_db):
    for dias in (20, 13, 6):
        registro(fake_db, dias, 10, modo="autoguiado")
    t = pdf_texto(kine_a.get(URL))
    assert "3 en casa y 0 presenciales" in t and "Solo entrena cuando viene al centro" not in t
