"""Texto escrito por un usuario que intenta hacer algo (HTML, formulas de Excel, marcado del PDF) se muestra como texto y nada mas."""

import io

import openpyxl

ATAQUES = ["=cmd|' /C calc'!A0", "+1+1", "-2+3", "@SUM(1+1)", "<script>alert(1)</script>", "<b>negrita</b>&amp;", "<para><font color=red>x</font></para>", "😀 ñandú \u202eabc"]


def _poner_nombre(fake_db, nombre):
    fila = [f for f in fake_db.rows("Pacientes") if f["id_paciente"] == 1][0]
    fila["nombre_completo"] = nombre


def test_el_excel_escribe_los_textos_como_texto_nunca_como_formula(kine_a, fake_db):
    for ataque in ATAQUES:
        _poner_nombre(fake_db, ataque)
        for ruta in ("/paciente/1/datos.xlsx", "/panel/datos.xlsx"):
            r = kine_a.get(ruta)
            assert r.status_code == 200, (ataque, ruta)
            for hoja in openpyxl.load_workbook(io.BytesIO(r.data)):
                for fila in hoja.iter_rows():
                    for celda in fila:
                        assert celda.data_type != "f", (ataque, ruta, celda.coordinate, celda.value)


def test_el_pdf_no_interpreta_el_marcado_del_nombre(kine_a, fake_db):
    for ataque in ATAQUES:
        _poner_nombre(fake_db, ataque)
        r = kine_a.get("/paciente/1/reporte.pdf")
        assert r.status_code == 200 and r.data.startswith(b"%PDF"), ataque


def test_el_nombre_con_html_se_escapa_en_la_ficha_y_el_listado(kine_a, fake_db):
    _poner_nombre(fake_db, "<script>alert(1)</script><img src=x onerror=alert(2)>")
    for ruta in ("/paciente/1", "/paciente/1?pestana=evolucion", "/pacientes", "/panel", "/kinesiologo_main"):
        html = kine_a.get(ruta).get_data(as_text=True)
        assert "<script>alert(1)" not in html and "<img src=x" not in html, ruta
