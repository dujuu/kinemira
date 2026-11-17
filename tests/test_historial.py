"""HU-05: historial de evaluaciones con cámara en la ficha del paciente."""

import re

import pytest

from app.services import historial
from app.services.paginacion import paginar
from tests.conftest import texto


# ------------------------------------------------------------------ servicio puro
@pytest.mark.parametrize("segundos, esperado", [(0, "0:00"), (59.6, "1:00"), (75, "1:15"), (3725, "1:02:05"),
                                                (None, "—"), ("x", "—")])
def test_duracion_en_texto(segundos, esperado):
    assert historial.duracion_texto(segundos) == esperado


def test_las_alertas_se_escriben_en_lenguaje_claro_con_su_plural():
    r = {"repeticiones_incompletas": 1, "movimientos_bruscos": 3, "alertas_asimetria": 0}
    assert historial.alertas_de(r) == ["1 repetición incompleta", "3 movimientos bruscos"]
    assert historial.alertas_de({}) == []


def test_la_fila_resuelve_ejercicio_y_cae_a_un_texto_si_fue_eliminado():
    fila = historial.fila_de({"id": 1, "finalizado_en": "2026-10-20T15:00:00+00:00", "repeticiones": 8, "duracion": 62,
                              "motivo_fin": "desconexion", "Ejercicios": {"nombre": "Sentarse y pararse", "tipo": "equilibrio"}})
    assert (fila["ejercicio"], fila["categoria"], fila["duracion"]) == ("Sentarse y pararse", "Equilibrio", "1:02")
    assert "Cortada" in fila["motivo"]
    assert historial.fila_de({"id": 2, "Ejercicios": None})["ejercicio"] == "Ejercicio eliminado"


def test_paginar_vuelve_a_la_ultima_pagina_si_se_pide_una_que_no_existe():
    datos = list(range(25))
    consulta = lambda offset, limite: (datos[offset:offset + limite], len(datos))  # noqa: E731
    p = paginar(consulta, 99, 10)
    assert (p.pagina, p.paginas_total, p.filas, p.total) == (3, 3, [20, 21, 22, 23, 24], 25)
    assert paginar(consulta, 0, 10).pagina == 1 and paginar(lambda o, l: ([], 0), 1, 10).paginas_total == 1  # noqa: E741


# ------------------------------------------------------------------- en la ficha
def registro(id_, fecha, **extra):
    return {"id": id_, "fk_id_paciente": 1, "fk_id_rutina": 1, "fk_id_ejercicio": 9, "finalizado_en": fecha,
            "repeticiones": 6, "duracion": 45, "motivo_fin": "finalizada", "repeticiones_incompletas": 0,
            "movimientos_bruscos": 0, "alertas_asimetria": 0, **extra}


def test_un_paciente_sin_evaluaciones_muestra_un_mensaje_claro(kine_a):
    t = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert "Aún no hay evaluaciones con cámara" in t and "<table" not in t


def test_lista_los_registros_del_mas_reciente_al_mas_antiguo_con_ejercicio_y_alertas(kine_a, fake_db):
    fake_db.rows("Registros").extend([
        registro(1, "2026-10-01T15:00:00+00:00", repeticiones=4),
        registro(2, "2026-10-20T15:00:00+00:00", repeticiones=9, movimientos_bruscos=2),
        registro(3, "2026-10-10T15:00:00+00:00", repeticiones=7, repeticiones_incompletas=1),
    ])
    t = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert t.index("20 oct") < t.index("10 oct") < t.index(">1 oct")
    assert "<strong>Sentadilla</strong>" in t and "2 movimientos bruscos" in t and "1 repetición incompleta" in t
    assert "3 evaluaciones registradas" in t and "Sin alertas" in t


def test_solo_muestra_los_registros_de_ese_paciente(kine_a, fake_db):
    fake_db.rows("Registros").extend([registro(1, "2026-10-01T15:00:00+00:00"),
                                      {**registro(2, "2026-10-02T15:00:00+00:00"), "fk_id_paciente": 3, "repeticiones": 77}])
    assert "77" not in texto(kine_a.get("/paciente/1?pestana=historial"))


def test_pagina_de_a_diez_y_conserva_la_pestana(kine_a, fake_db):
    fake_db.rows("Registros").extend(registro(i, f"2026-10-{i:02d}T15:00:00+00:00") for i in range(1, 16))
    p1, p2 = (texto(kine_a.get(f"/paciente/1?pestana=historial&pagina={n}")) for n in (1, 2))
    assert "Página 1 de 2" in p1 and "pestana=historial&amp;pagina=2" in p1 and "15 oct" in p1 and re.search(r">6 oct", p1) and not re.search(r">5 oct", p1)
    assert "Página 2 de 2" in p2 and re.search(r">5 oct", p2) and not re.search(r">6 oct", p2)
    fuera = texto(kine_a.get("/paciente/1?pestana=historial&pagina=99"))
    assert "Página 2 de 2" in fuera
    assert "Página 1 de 2" in texto(kine_a.get("/paciente/1?pestana=historial&pagina=abc"))


def test_no_se_ve_el_historial_de_un_paciente_ajeno(kine_a, fake_db):
    assert kine_a.get("/paciente/3?pestana=historial").status_code == 403


def test_la_ficha_ofrece_la_pestana_del_historial(kine_a):
    assert "pestana=historial" in kine_a.get("/paciente/1").get_data(as_text=True)


def test_cada_fila_del_historial_dice_donde_se_hizo():
    base = {"id": 1, "Ejercicios": {"nombre": "Sentarse y pararse"}}
    assert historial.fila_de({**base, "modo": "autoguiado"})["lugar"] == "casa"
    assert historial.fila_de({**base, "modo": "supervisado"})["lugar"] == "presencial"
    assert historial.fila_de({**base, "modo": "rutina"})["lugar"] == "presencial"
    assert historial.fila_de(base)["lugar"] == "presencial"                       # lo anterior a las capsulas
