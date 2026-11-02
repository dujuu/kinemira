"""HU-34: el resumen de las pruebas con usuarios aplica los criterios sin inventar (datos sintéticos, solo de prueba)."""

import csv

import pytest

from scripts import resumir_pruebas as rp


def fila(p, tarea, resultado, rol="persona_mayor"):
    return {"participante": p, "rol": rol, "tarea": tarea, "resultado": resultado, "tiempo_seg": "", "observacion": ""}


def persona(p, **cambios):
    """Una persona que lo logra todo sola; ``cambios`` pisa tareas concretas (clave «t8» = tarea 8)."""
    tareas = {t: "sola" for t in (*rp.TAREAS_MAYOR, "L")}
    tareas.update({k[1:]: v for k, v in cambios.items()})
    return [fila(p, t, r) for t, r in tareas.items()]


def estado(ev, prefijo):
    return next(v for k, v in ev["criterios"].items() if k.startswith(prefijo))[0]


def test_sin_datos_nada_se_da_por_cumplido():
    ev = rp.evaluar([], [])
    assert {e for e, _ in ev["criterios"].values()} == {rp.NO_EVALUABLE}
    assert ev["supuesto_s1"] == rp.NO_EVALUABLE


def test_con_menos_de_tres_personas_no_es_evaluable_aunque_todo_salga_bien():
    ev = rp.evaluar(persona("P1") + persona("P2"), [])
    assert estado(ev, "C1") == estado(ev, "C2") == estado(ev, "C3") == rp.NO_EVALUABLE


def test_tres_personas_que_lo_logran_todo_cumplen_los_criterios():
    ev = rp.evaluar(persona("P1") + persona("P2") + persona("P3"), [{"id": "H1", "participante": "P1", "tarea": "5", "descripcion": "x", "gravedad": "menor", "estado": "abierto", "evidencia": ""}])
    assert [estado(ev, c) for c in ("C1", "C2", "C3", "C4", "C5")] == [rp.CUMPLE] * 5 and ev["supuesto_s1"] == rp.CUMPLE


def test_cuatro_de_cinco_alcanza_pero_tres_de_cinco_no():
    cuatro = sum([persona(f"P{i}") for i in range(1, 5)], []) + persona("P5", t3="con_ayuda")
    assert estado(rp.evaluar(cuatro, []), "C2") == rp.CUMPLE
    tres = sum([persona(f"P{i}") for i in range(1, 4)], []) + persona("P4", t1="con_ayuda") + persona("P5", t8="no_logro")
    ev = rp.evaluar(tres, [])
    assert estado(ev, "C2") == rp.NO_CUMPLE and "3 de 5" in ev["criterios"][next(k for k in ev["criterios"] if k.startswith("C2"))][1]


def test_completar_la_capsula_con_ayuda_cuenta_para_la_meta_pero_no_para_la_autonomia():
    filas = persona("P1", t8="con_ayuda") + persona("P2", t8="con_ayuda") + persona("P3", t8="con_ayuda")
    ev = rp.evaluar(filas, [])
    assert estado(ev, "C1") == rp.CUMPLE and estado(ev, "C2") == rp.NO_CUMPLE


def test_una_tarea_que_falla_en_dos_personas_incumple_el_c3():
    ev = rp.evaluar(persona("P1", t6="con_ayuda") + persona("P2", t6="no_logro") + persona("P3"), [])
    assert estado(ev, "C3") == rp.NO_CUMPLE
    assert "tarea 6: P1, P2" in ev["criterios"][next(k for k in ev["criterios"] if k.startswith("C3"))][1]
    assert estado(rp.evaluar(persona("P1", t6="con_ayuda") + persona("P2") + persona("P3"), []), "C3") == rp.CUMPLE


def test_quien_no_puede_leer_incumple_el_c4_y_sin_dato_no_es_evaluable():
    assert estado(rp.evaluar(persona("P1", tL="no_logro") + persona("P2") + persona("P3"), []), "C4") == rp.NO_CUMPLE
    sin_lectura = [f for f in persona("P1") + persona("P2") + persona("P3") if f["tarea"] != "L"]
    assert estado(rp.evaluar(sin_lectura, []), "C4") == rp.NO_EVALUABLE


def test_un_bloqueante_abierto_incumple_y_corregido_cumple():
    base = persona("P1") + persona("P2") + persona("P3")
    h = {"id": "H1", "participante": "P1", "tarea": "3", "descripcion": "No ve el botón", "gravedad": "bloqueante", "estado": "abierto", "evidencia": ""}
    assert estado(rp.evaluar(base, [h]), "C5") == rp.NO_CUMPLE
    assert estado(rp.evaluar(base, [{**h, "estado": "corregido"}]), "C5") == rp.CUMPLE
    assert estado(rp.evaluar(base, []), "C5") == rp.NO_EVALUABLE                     # sin hallazgos aún no se afirma nada


def test_faltan_tareas_de_autonomia_no_se_cuentan_como_logradas():
    faltante = [f for f in persona("P3") if f["tarea"] != "8"]
    ev = rp.evaluar(persona("P1") + persona("P2") + faltante, [])
    assert estado(ev, "C2") == rp.NO_EVALUABLE and "P3" in ev["criterios"][next(k for k in ev["criterios"] if k.startswith("C2"))][1]


@pytest.mark.parametrize("mala", [fila("P1", "1", "bien"), fila("P1", "1", "sola", rol="abuelo"), fila("", "1", "sola")])
def test_un_valor_mal_escrito_se_rechaza_con_su_linea(mala):
    with pytest.raises(ValueError, match="línea 2"):
        rp.evaluar([mala], [])


def test_el_s2_nunca_se_da_por_evaluado_con_una_sesion():
    assert "No evaluable con una sesión" in rp.informe(persona("P1") + persona("P2") + persona("P3"), [])


def test_las_plantillas_vacias_del_repositorio_dan_no_evaluable(capsys):
    assert rp.main([]) == 0
    assert "No evaluable" in capsys.readouterr().out


def test_el_programa_lee_los_csv_de_una_carpeta(tmp_path, capsys):
    with open(tmp_path / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["participante", "rol", "tarea", "resultado", "tiempo_seg", "observacion"])
        w.writeheader()
        w.writerows(persona("P1") + persona("P2") + persona("P3"))
    (tmp_path / "hallazgos.csv").write_text("id,participante,tarea,descripcion,gravedad,estado,evidencia\n", encoding="utf-8")
    assert rp.main(["--carpeta", str(tmp_path)]) == 0
    salida = capsys.readouterr().out
    assert "Personas mayores con datos: 3" in salida and "| 8 | S | S | S |" in salida


def test_un_csv_con_columnas_distintas_da_error_claro(tmp_path, capsys):
    (tmp_path / "resultados.csv").write_text("a,b\n", encoding="utf-8")
    (tmp_path / "hallazgos.csv").write_text("id\n", encoding="utf-8")
    assert rp.main(["--carpeta", str(tmp_path)]) == 2 and "faltan las columnas" in capsys.readouterr().err
