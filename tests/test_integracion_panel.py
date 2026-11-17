"""Panel de rendimiento y perfil sensorial contra Postgres real (Supabase local).

Lo que el repositorio falso NO puede decir: que la base corta cada respuesta en 1000 filas (``max_rows``), que la lectura por paginas la
sortea sin perder las series mas recientes, y que las columnas nuevas de ``Pacientes`` tienen su valor por defecto y su restriccion.

Requiere `supabase start` y SUPABASE_ANON_KEY + SUPABASE_TEST_SERVICE_KEY en el entorno; si faltan, se saltan."""

import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
CLAVE = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
TOTAL = 1050                       # mas que el max_rows de la base (1000)


def _disponible():
    if not (CLAVE and os.environ.get("SUPABASE_ANON_KEY")):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": CLAVE}, timeout=2)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible")

CAB = {"apikey": CLAVE or "", "Authorization": f"Bearer {CLAVE}", "Content-Type": "application/json", "Prefer": "return=representation"}


def api(metodo, ruta, extra=None, **kw):
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers={**CAB, **(extra or {})}, timeout=60, **kw)


@pytest.fixture
def paciente():
    kine = api("GET", "Usuarios?rol=eq.Kinesiologo&limit=1").json()[0]["id"]
    ninguna = api("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    p = api("POST", "Pacientes", json={"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna, "nombre_completo": "Paciente panel (prueba)"}).json()[0]
    yield p
    api("DELETE", f"Pacientes?id_paciente=eq.{p['id_paciente']}")             # cascada: sus registros


@pytest.fixture
def repo():
    from supabase import create_client

    from app.repositories import Repositorio
    return Repositorio(create_client(URL, CLAVE))


@pytest.fixture
def ejercicio():
    e = api("POST", "Ejercicios", json={"nombre": "Ejercicio panel (prueba)", "tipo": "fortalecimiento"}).json()[0]
    yield e["id"]
    api("DELETE", f"Ejercicios?id=eq.{e['id']}")


def _sembrar(paciente, ejercicio, cuantos):
    base = datetime.now(timezone.utc) - timedelta(days=60)
    filas = [{"fk_id_paciente": paciente["id_paciente"], "fk_id_ejercicio": ejercicio, "medicion": "camara", "repeticiones": i,
              "finalizado_en": (base + timedelta(minutes=i)).isoformat(), "iniciado_en": (base + timedelta(minutes=i)).isoformat()}
             for i in range(cuantos)]
    for desde in range(0, cuantos, 500):
        assert api("POST", "Registros", json=filas[desde:desde + 500], extra={"Prefer": "return=minimal"}).status_code == 201


def test_la_base_corta_cada_respuesta_en_mil_filas_aunque_se_pidan_mas(paciente, ejercicio):
    _sembrar(paciente, ejercicio, TOTAL)
    una_sola = api("GET", f"Registros?fk_id_paciente=eq.{paciente['id_paciente']}&order=finalizado_en.asc&limit=2000").json()
    assert len(una_sola) == 1000                                                  # el defecto: con una sola consulta se pierden las ultimas 50


def test_la_lectura_por_paginas_trae_todas_las_series_y_en_orden(paciente, ejercicio, repo):
    _sembrar(paciente, ejercicio, TOTAL)
    todas = repo.listar_registros_para_evolucion(paciente["id_paciente"])
    assert len(todas) == TOTAL
    assert [r["repeticiones"] for r in todas] == list(range(TOTAL))              # de la mas antigua a la mas reciente, sin huecos ni repetidas
    assert todas[0]["Ejercicios"]["nombre"] == "Ejercicio panel (prueba)" and todas[-1]["repeticiones"] == TOTAL - 1


def test_el_tope_se_respeta_y_la_lectura_de_varios_pacientes_filtra_por_fecha(paciente, ejercicio, repo):
    _sembrar(paciente, ejercicio, 30)
    assert len(repo.listar_registros_para_evolucion(paciente["id_paciente"], limite=12)) == 12
    desde = (datetime.now(timezone.utc) - timedelta(days=60) + timedelta(minutes=19, seconds=30)).isoformat()    # con margen: se sembró unos segundos antes
    filas = repo.listar_registros_recientes_de([paciente["id_paciente"]], desde)
    assert [r["repeticiones"] for r in filas] == list(range(20, 30)) and repo.listar_registros_recientes_de([], desde) == []


def test_el_perfil_sensorial_nace_normal_y_solo_admite_los_tres_niveles(paciente):
    assert (paciente["vision"], paciente["audicion"]) == ("normal", "normal")
    ruta = f"Pacientes?id_paciente=eq.{paciente['id_paciente']}"
    assert api("PATCH", ruta, json={"vision": "ausente", "audicion": "reducida"}).status_code == 200
    assert api("PATCH", ruta, json={"vision": "ciego"}).status_code in (400, 409)            # restriccion de la base
    assert api("PATCH", ruta, json={"audicion": None}).status_code in (400, 409)             # no admite nulos
    fila = api("GET", f"{ruta}&select=vision,audicion").json()[0]
    assert fila == {"vision": "ausente", "audicion": "reducida"}
