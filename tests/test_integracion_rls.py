"""HU-30 contra Postgres real: las politicas de fila aislan a cada rol, con JWT firmados como los firma el servidor.

Requiere `supabase start` y en el entorno SUPABASE_TEST_ANON_KEY, SUPABASE_TEST_SERVICE_KEY y SUPABASE_TEST_JWT_SECRET (el CI las entrega).
Cada caso consulta PostgREST igual que la aplicacion: apikey anon + Authorization con el JWT de la identidad.
"""

import os
import time

import httpx
import pytest

from app.auth import hash_password
from app.repositories.identidad import Identidad, emitir_jwt

URL = os.environ.get("SUPABASE_URL", "http://127.0.0.1:54321")
SERVICIO = os.environ.get("SUPABASE_TEST_SERVICE_KEY")
ANON = os.environ.get("SUPABASE_TEST_ANON_KEY")
SECRETO = os.environ.get("SUPABASE_TEST_JWT_SECRET")


def _disponible():
    if not (SERVICIO and ANON and SECRETO):
        return False
    try:
        httpx.get(f"{URL}/rest/v1/", headers={"apikey": SERVICIO}, timeout=2)
    except httpx.HTTPError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _disponible(), reason="Supabase local no disponible")


def _cab(token=None, apikey=None):
    c = {"apikey": apikey or ANON, "Content-Type": "application/json", "Prefer": "return=representation"}
    if token:
        c["Authorization"] = f"Bearer {token}"
    return c


class Quien:
    """Una identidad: hace peticiones a PostgREST con su JWT (o sin ninguno)."""

    def __init__(self, identidad=None, token=None):
        self.token = token or (emitir_jwt(identidad, SECRETO) if identidad else None)

    def pedir(self, metodo, ruta, **kw):
        return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=_cab(self.token), timeout=10, **kw)

    def ver(self, ruta):
        r = self.pedir("GET", ruta)
        return r.json() if r.status_code == 200 else None


def servicio(metodo, ruta, **kw):
    return httpx.request(metodo, f"{URL}/rest/v1/{ruta}", headers=_cab(SERVICIO, SERVICIO), timeout=10, **kw)


def _crear(tabla, datos):
    r = servicio("POST", tabla, json=datos)
    assert r.status_code == 201, r.text
    return r.json()[0]


def _limpiar():
    servicio("DELETE", "Pacientes?nombre_completo=like.*HU30*")      # cascada: cuenta, sesiones, registros, asignaciones
    servicio("DELETE", "Capsulas?nombre=like.*HU30*")
    servicio("DELETE", "Usuarios?username=like.hu30_*")


@pytest.fixture(scope="module")
def mundo():
    """Dos kinesiologos, un paciente de cada uno con su cuenta, una capsula y registros de cada kinesiologo."""
    _limpiar()
    ninguna = servicio("GET", "Limitaciones?nombre=eq.Ninguna&select=id").json()[0]["id"]
    ejercicio = servicio("GET", "Ejercicios?select=id&limit=1").json()[0]["id"]
    clave = hash_password("clave12345")
    k1 = _crear("Usuarios", {"username": "hu30_k1", "password": clave, "rol": "Kinesiologo", "nombre_completo": "K1 HU30"})
    k2 = _crear("Usuarios", {"username": "hu30_k2", "password": clave, "rol": "Kinesiologo", "nombre_completo": "K2 HU30"})
    admin = servicio("GET", "Usuarios?username=eq.admin&select=id").json()[0]
    p1 = _crear("Pacientes", {"fk_id_kinesiologo": k1["id"], "fk_id_limitacion": ninguna, "nombre_completo": "Paciente 1 HU30"})
    p2 = _crear("Pacientes", {"fk_id_kinesiologo": k2["id"], "fk_id_limitacion": ninguna, "nombre_completo": "Paciente 2 HU30"})
    u1 = _crear("Usuarios", {"username": "hu30_p1", "password": clave, "rol": "Paciente", "nombre_completo": "P1",
                             "fk_id_paciente": p1["id_paciente"]})
    u2 = _crear("Usuarios", {"username": "hu30_p2", "password": clave, "rol": "Paciente", "nombre_completo": "P2",
                             "fk_id_paciente": p2["id_paciente"]})
    c1 = _crear("Capsulas", {"fk_id_usuario": k1["id"], "nombre": "Capsula K1 HU30", "objetivo": "salud"})
    c2 = _crear("Capsulas", {"fk_id_usuario": k2["id"], "nombre": "Capsula K2 HU30", "objetivo": "salud"})
    for c in (c1, c2):
        _crear("CapsulaEjercicios", {"fk_id_capsula": c["id"], "fk_id_ejercicio": ejercicio, "orden": 10, "series": 1, "cantidad": 5})
    _crear("AsignacionesCapsula", {"fk_id_capsula": c1["id"], "fk_id_paciente": p1["id_paciente"], "fecha_inicio": "2026-01-01", "fecha_termino": "2099-12-31",
                                   "creado_por": k1["id"]})
    s1 = _crear("Sesiones", {"fk_id_paciente": p1["id_paciente"], "fecha": "2026-01-02", "objetivo": "s1"})
    s2 = _crear("Sesiones", {"fk_id_paciente": p2["id_paciente"], "fecha": "2026-01-02", "objetivo": "s2"})
    for p, s in ((p1, s1), (p2, s2)):
        _crear("Registros", {"fk_id_paciente": p["id_paciente"], "fk_id_sesion": s["id"], "fk_id_ejercicio": ejercicio, "repeticiones": 3})
    datos = dict(k1=k1, k2=k2, admin=admin, p1=p1, p2=p2, u1=u1, u2=u2, c1=c1, c2=c2, s1=s1, s2=s2, ejercicio=ejercicio, ninguna=ninguna)
    try:
        yield {
            **datos,
            "como_k1": Quien(Identidad(k1["id"], "Kinesiologo")), "como_k2": Quien(Identidad(k2["id"], "Kinesiologo")),
            "como_admin": Quien(Identidad(admin["id"], "Administrador")),
            "como_p1": Quien(Identidad(u1["id"], "Paciente", p1["id_paciente"])),
            "como_p2": Quien(Identidad(u2["id"], "Paciente", p2["id_paciente"])),
        }
    finally:
        _limpiar()


def denegado(r):
    """La base nego la operacion: error de permiso, o ninguna fila afectada (la politica oculta la fila)."""
    return r.status_code in (401, 403) or (r.status_code == 200 and r.json() == [])


def ids(filas, columna="id"):
    return {f[columna] for f in filas}


# ----------------------------------------------------------------------------------------------- sin identidad
@pytest.mark.parametrize("tabla", ["Usuarios", "Pacientes", "Sesiones", "Rutinas", "Registros", "Capsulas", "Ejercicios",
                                   "AsignacionesCapsula", "AccesosPaciente", "Auditoria", "Limitaciones"])
def test_sin_identidad_no_se_puede_leer_nada(mundo, tabla):
    r = Quien().pedir("GET", f"{tabla}?select=*&limit=1")
    assert r.status_code in (401, 403), (tabla, r.status_code, r.text)


@pytest.mark.parametrize("token", ["no.es.un.jwt", emitir_jwt(Identidad(1, "Administrador"), "otra-clave-que-no-es-la-del-proyecto-00000")])
def test_un_jwt_invalido_o_firmado_con_otra_clave_se_rechaza(mundo, token):
    assert Quien(token=token).pedir("GET", "Pacientes?select=*").status_code == 401


def test_un_jwt_vencido_se_rechaza(mundo):
    viejo = emitir_jwt(Identidad(mundo["k1"]["id"], "Kinesiologo"), SECRETO, ahora=time.time() - 3600)
    assert Quien(token=viejo).pedir("GET", "Pacientes?select=*").status_code == 401


# ------------------------------------------------------------------------------------------------ kinesiologo
def test_el_kinesiologo_solo_ve_sus_pacientes(mundo):
    visibles = ids(mundo["como_k1"].ver("Pacientes?select=id_paciente"), "id_paciente")
    assert mundo["p1"]["id_paciente"] in visibles and mundo["p2"]["id_paciente"] not in visibles
    assert mundo["como_k1"].ver(f"Pacientes?id_paciente=eq.{mundo['p2']['id_paciente']}") == []


def test_el_kinesiologo_no_modifica_ni_crea_pacientes_ajenos(mundo):
    k1 = mundo["como_k1"]
    r = k1.pedir("PATCH", f"Pacientes?id_paciente=eq.{mundo['p2']['id_paciente']}", json={"nombre_completo": "robado"})
    assert denegado(r)                                                   # la fila no es visible: 0 filas afectadas
    r = k1.pedir("POST", "Pacientes", json={"fk_id_kinesiologo": mundo["k2"]["id"], "fk_id_limitacion": mundo["ninguna"],
                                            "nombre_completo": "a nombre de otro"})
    assert r.status_code in (401, 403)
    # y no puede traspasarse un paciente propio a otro kinesiologo
    r = k1.pedir("PATCH", f"Pacientes?id_paciente=eq.{mundo['p1']['id_paciente']}", json={"fk_id_kinesiologo": mundo["k2"]["id"]})
    assert r.status_code in (401, 403)


def test_el_kinesiologo_crea_un_paciente_propio_y_lo_recibe_de_vuelta(mundo):
    r = mundo["como_k1"].pedir("POST", "Pacientes", json={"fk_id_kinesiologo": mundo["k1"]["id"], "fk_id_limitacion": mundo["ninguna"],
                                                           "nombre_completo": "Creado por K1 HU30"})
    try:
        assert r.status_code == 201 and r.json()[0]["nombre_completo"] == "Creado por K1 HU30"
    finally:
        servicio("DELETE", "Pacientes?nombre_completo=eq.Creado por K1 HU30")


def test_lo_que_cuelga_de_un_paciente_sigue_a_su_kinesiologo(mundo):
    k1 = mundo["como_k1"]
    assert ids(k1.ver("Sesiones?select=id")) >= {mundo["s1"]["id"]} and mundo["s2"]["id"] not in ids(k1.ver("Sesiones?select=id"))
    regs = k1.ver("Registros?select=fk_id_paciente")
    assert {r["fk_id_paciente"] for r in regs} == {mundo["p1"]["id_paciente"]}
    assert mundo["como_k2"].ver(f"Sesiones?id=eq.{mundo['s1']['id']}") == []


def test_las_capsulas_son_privadas_de_su_autor(mundo):
    assert mundo["c1"]["id"] in ids(mundo["como_k1"].ver("Capsulas?select=id"))
    assert mundo["c2"]["id"] not in ids(mundo["como_k1"].ver("Capsulas?select=id"))
    assert mundo["como_k1"].ver(f"CapsulaEjercicios?fk_id_capsula=eq.{mundo['c2']['id']}") == []
    r = mundo["como_k1"].pedir("PATCH", f"Capsulas?id=eq.{mundo['c2']['id']}", json={"nombre": "mia ahora"})
    assert denegado(r)


def test_no_se_asigna_la_capsula_de_otro_ni_a_un_paciente_ajeno(mundo):
    k1 = mundo["como_k1"]
    ajena = {"fk_id_capsula": mundo["c2"]["id"], "fk_id_paciente": mundo["p1"]["id_paciente"], "fecha_inicio": "2026-02-01", "fecha_termino": "2026-02-28",
             "creado_por": mundo["k1"]["id"]}
    assert k1.pedir("POST", "AsignacionesCapsula", json=ajena).status_code in (401, 403)
    a_ajeno = {**ajena, "fk_id_capsula": mundo["c1"]["id"], "fk_id_paciente": mundo["p2"]["id_paciente"]}
    assert k1.pedir("POST", "AsignacionesCapsula", json=a_ajeno).status_code in (401, 403)


def test_las_funciones_de_capsula_respetan_las_politicas(mundo):
    k1 = mundo["como_k1"]
    items = [{"fk_id_ejercicio": mundo["ejercicio"], "series": 1, "cantidad": 5}]
    ok = k1.pedir("POST", "rpc/guardar_capsula", json={"p_id": None, "p_usuario": mundo["k1"]["id"], "p_nombre": "RPC HU30",
                                                       "p_objetivo": "salud", "p_notas": None, "p_items": items})
    try:
        assert ok.status_code == 200, ok.text
        ajeno = k1.pedir("POST", "rpc/guardar_capsula", json={"p_id": None, "p_usuario": mundo["k2"]["id"], "p_nombre": "RPC ajena",
                                                              "p_objetivo": "salud", "p_notas": None, "p_items": items})
        assert ajeno.status_code >= 400
    finally:
        servicio("DELETE", "Capsulas?nombre=in.(RPC HU30,RPC ajena)")


def test_el_kinesiologo_no_lee_la_auditoria(mundo):
    assert mundo["como_k1"].pedir("GET", "Auditoria?select=*").json() == []


# ------------------------------------------------------------------------------------------------- paciente
def test_la_persona_mayor_solo_ve_su_propia_ficha_y_su_historial(mundo):
    p1 = mundo["como_p1"]
    assert ids(p1.ver("Pacientes?select=id_paciente"), "id_paciente") == {mundo["p1"]["id_paciente"]}
    regs = p1.ver("Registros?select=fk_id_paciente")
    assert regs and {r["fk_id_paciente"] for r in regs} == {mundo["p1"]["id_paciente"]}
    assert p1.ver(f"Pacientes?id_paciente=eq.{mundo['p2']['id_paciente']}") == []
    assert p1.ver(f"Registros?fk_id_paciente=eq.{mundo['p2']['id_paciente']}") == []


def test_la_persona_mayor_ve_su_capsula_asignada_y_ninguna_otra(mundo):
    p1 = mundo["como_p1"]
    assert ids(p1.ver("Capsulas?select=id")) == {mundo["c1"]["id"]}
    assert ids(p1.ver("CapsulaEjercicios?select=fk_id_capsula"), "fk_id_capsula") == {mundo["c1"]["id"]}
    assert ids(p1.ver("AsignacionesCapsula?select=fk_id_paciente"), "fk_id_paciente") == {mundo["p1"]["id_paciente"]}
    assert mundo["como_p2"].ver("Capsulas?select=id") == []                      # P2 no tiene cápsula asignada


@pytest.mark.parametrize("tabla", ["Sesiones", "Rutinas", "RutinaEjercicios", "AccesosPaciente"])
def test_la_persona_mayor_no_ve_el_trabajo_del_kinesiologo(mundo, tabla):
    assert mundo["como_p1"].ver(f"{tabla}?select=*") == []


def test_la_persona_mayor_no_puede_escribir_nada(mundo):
    p1, pid = mundo["como_p1"], mundo["p1"]["id_paciente"]
    assert denegado(p1.pedir("PATCH", f"Pacientes?id_paciente=eq.{pid}", json={"peso": 1}))
    assert denegado(p1.pedir("POST", "Registros", json={"fk_id_paciente": pid, "fk_id_ejercicio": mundo["ejercicio"], "repeticiones": 99}))
    assert denegado(p1.pedir("DELETE", f"Registros?fk_id_paciente=eq.{pid}"))
    assert denegado(p1.pedir("POST", "Sesiones", json={"fk_id_paciente": pid, "fecha": "2026-03-03"}))
    antes = servicio("GET", f"Pacientes?id_paciente=eq.{pid}&select=peso").json()[0]["peso"]
    assert antes is None                                                  # no cambio nada
    assert servicio("GET", f"Registros?fk_id_paciente=eq.{pid}&select=id").json()                # y su historial sigue ahi


def test_la_persona_mayor_solo_ve_su_cuenta_de_usuario(mundo):
    visibles = ids(mundo["como_p1"].ver("Usuarios?select=id"))
    assert visibles == {mundo["u1"]["id"]}


# --------------------------------------------------------------------------------------------- administrador
def test_el_administrador_ve_cuentas_pacientes_y_auditoria_pero_no_las_capsulas(mundo):
    a = mundo["como_admin"]
    assert {mundo["k1"]["id"], mundo["k2"]["id"]} <= ids(a.ver("Usuarios?select=id"))
    assert {mundo["p1"]["id_paciente"], mundo["p2"]["id_paciente"]} <= ids(a.ver("Pacientes?select=id_paciente"), "id_paciente")
    assert a.pedir("GET", "Auditoria?select=id&limit=1").status_code == 200
    assert a.ver("Capsulas?select=id") == []


def test_solo_el_administrador_escribe_la_biblioteca(mundo):
    datos = {"nombre": "Ejercicio HU30", "tipo": "equilibrio", "dificultad": "baja", "fk_id_usuario": mundo["admin"]["id"]}
    assert mundo["como_k1"].pedir("POST", "Ejercicios", json=datos).status_code in (401, 403)
    assert mundo["como_p1"].pedir("POST", "Ejercicios", json=datos).status_code in (401, 403)
    r = mundo["como_admin"].pedir("POST", "Ejercicios", json=datos)
    try:
        assert r.status_code == 201, r.text
    finally:
        servicio("DELETE", "Ejercicios?nombre=eq.Ejercicio HU30")


# ---------------------------------------------------------------------------------------------- contrasenas
@pytest.mark.parametrize("quien", ["como_k1", "como_p1", "como_admin"])
def test_ninguna_identidad_puede_leer_la_contrasena_de_nadie(mundo, quien):
    r = mundo[quien].pedir("GET", "Usuarios?select=password")
    assert r.status_code in (401, 403)
    assert mundo[quien].pedir("GET", "Usuarios?select=*").status_code in (401, 403)       # '*' incluye password


def test_nadie_con_identidad_de_usuario_cambia_cuentas(mundo):
    for quien in ("como_k1", "como_p1", "como_admin"):
        assert mundo[quien].pedir("PATCH", f"Usuarios?id=eq.{mundo['k2']['id']}", json={"nombre_completo": "x"}).status_code in (401, 403)


# ------------------------------------------------------------------------------ observaciones y ajuste (HU-25)
def test_las_observaciones_son_del_kinesiologo_de_su_paciente(mundo):
    k1, k2 = mundo["como_k1"], mundo["como_k2"]
    p1 = mundo["p1"]["id_paciente"]
    ok = k1.pedir("POST", "Observaciones", json={"fk_id_paciente": p1, "fk_id_usuario": mundo["k1"]["id"], "texto": "Mejora el equilibrio"})
    assert ok.status_code == 201 and ok.json()[0]["texto"] == "Mejora el equilibrio"
    assert [o["texto"] for o in k1.ver(f"Observaciones?fk_id_paciente=eq.{p1}")] == ["Mejora el equilibrio"]
    for ajeno in (mundo["como_k2"], mundo["como_admin"], mundo["como_p1"]):
        assert ajeno.ver(f"Observaciones?fk_id_paciente=eq.{p1}") in ([], None)                # ni las ve
    # no se anota sobre un paciente ajeno ni a nombre de otro
    assert denegado(k2.pedir("POST", "Observaciones", json={"fk_id_paciente": p1, "fk_id_usuario": mundo["k2"]["id"], "texto": "x"}))
    assert denegado(k1.pedir("POST", "Observaciones", json={"fk_id_paciente": p1, "fk_id_usuario": mundo["k2"]["id"], "texto": "x"}))
    assert denegado(mundo["como_p1"].pedir("POST", "Observaciones", json={"fk_id_paciente": p1, "fk_id_usuario": mundo["u1"]["id"], "texto": "x"}))
    # y son un registro: no se editan ni se borran con una identidad de usuario
    assert denegado(k1.pedir("PATCH", f"Observaciones?fk_id_paciente=eq.{p1}", json={"texto": "otra cosa"}))
    assert denegado(k1.pedir("DELETE", f"Observaciones?fk_id_paciente=eq.{p1}"))
    assert servicio("GET", f"Observaciones?fk_id_paciente=eq.{p1}&select=texto").json() == [{"texto": "Mejora el equilibrio"}]


def test_una_observacion_vacia_o_enorme_la_rechaza_la_base(mundo):
    k1 = mundo["como_k1"]
    for texto in ("   ", "x" * 1001):
        assert k1.pedir("POST", "Observaciones", json={"fk_id_paciente": mundo["p1"]["id_paciente"],
                                                       "fk_id_usuario": mundo["k1"]["id"], "texto": texto}).status_code == 400


def test_ajustar_el_plan_es_atomico_y_no_toca_el_historial(mundo):
    from datetime import date, timedelta
    hoy = date.today()
    k1 = mundo["como_k1"]
    asig = _crear("AsignacionesCapsula", {"fk_id_capsula": mundo["c1"]["id"], "fk_id_paciente": mundo["p2"]["id_paciente"],
                                          "fecha_inicio": "2026-01-01", "fecha_termino": "2099-12-31", "creado_por": mundo["k2"]["id"]})
    # el kinesiologo 1 no puede ajustar el plan de un paciente ajeno (ni con su propia capsula)
    ajeno = k1.pedir("POST", "rpc/ajustar_plan", json={"p_asignacion": asig["id"], "p_usuario": mundo["k1"]["id"], "p_nombre": "robo HU30",
                                                       "p_hoy": hoy.isoformat()})
    assert ajeno.status_code >= 400
    assert servicio("GET", f"AsignacionesCapsula?id=eq.{asig['id']}").json()[0]["fecha_termino"] == "2099-12-31"
    assert servicio("GET", "Capsulas?nombre=eq.robo HU30").json() == []                      # tampoco quedo la copia a medias
    servicio("DELETE", f"AsignacionesCapsula?id=eq.{asig['id']}")

    vigente = servicio("GET", f"AsignacionesCapsula?fk_id_paciente=eq.{mundo['p1']['id_paciente']}&select=*").json()[0]
    r = k1.pedir("POST", "rpc/ajustar_plan", json={"p_asignacion": vigente["id"], "p_usuario": mundo["k1"]["id"],
                                                   "p_nombre": "Capsula K1 HU30 (ajuste)", "p_hoy": hoy.isoformat()})
    assert r.status_code == 200, r.text
    nuevo = r.json()[0]
    filas = servicio("GET", f"AsignacionesCapsula?fk_id_paciente=eq.{mundo['p1']['id_paciente']}&order=fecha_inicio").json()
    assert [f["fk_id_capsula"] for f in filas] == [mundo["c1"]["id"], nuevo["id_capsula"]]
    assert filas[0]["fecha_termino"] == hoy.isoformat()                                      # la vieja termina hoy y SIGUE ahi
    assert filas[1]["fecha_inicio"] == (hoy + timedelta(days=1)).isoformat()
    items = servicio("GET", f"CapsulaEjercicios?fk_id_capsula=eq.{nuevo['id_capsula']}").json()
    assert len(items) == 1                                                                   # la copia trae los ejercicios
    assert servicio("GET", f"CapsulaEjercicios?fk_id_capsula=eq.{mundo['c1']['id']}").json()   # y la original queda intacta
    # un registro de lo que hizo bajo el plan anterior sigue apuntando a el
    assert servicio("GET", f"Registros?fk_id_paciente=eq.{mundo['p1']['id_paciente']}&select=id").json()
    # ya no hay una asignacion vigente que ajustar con la fecha de hoy... salvo la nueva (desde manana): ajustar hoy otra vez falla limpio
    otra = k1.pedir("POST", "rpc/ajustar_plan", json={"p_asignacion": vigente["id"], "p_usuario": mundo["k1"]["id"],
                                                      "p_nombre": "otra HU30", "p_hoy": (hoy + timedelta(days=400)).isoformat()})
    assert otra.status_code >= 400


# ----------------------------------------------------------------------------------- incompatibilidades (HU-11)
def test_las_incompatibilidades_las_define_el_administrador_y_las_lee_cualquier_identidad(mundo):
    ej, lim = mundo["ejercicio"], mundo["ninguna"]
    items = [{"fk_id_limitacion": lim, "motivo": "definido por el cliente"}]
    try:
        for quien in ("como_k1", "como_p1"):
            r = mundo[quien].pedir("POST", "rpc/definir_incompatibilidades", json={"p_ejercicio": ej, "p_items": items, "p_usuario": mundo["k1"]["id"]})
            assert r.status_code in (401, 403), (quien, r.text)                       # solo el administrador
        assert servicio("GET", f"EjercicioIncompatibilidades?fk_id_ejercicio=eq.{ej}").json() == []
        r = mundo["como_admin"].pedir("POST", "rpc/definir_incompatibilidades", json={"p_ejercicio": ej, "p_items": items, "p_usuario": mundo["admin"]["id"]})
        assert r.status_code == 200 and r.json() == 1
        for quien in ("como_k1", "como_p1", "como_admin"):
            assert mundo[quien].ver(f"EjercicioIncompatibilidades?fk_id_ejercicio=eq.{ej}")[0]["motivo"] == "definido por el cliente"
        # nadie con identidad de usuario las escribe directo en la tabla
        for quien in ("como_k1", "como_admin"):
            assert denegado(mundo[quien].pedir("POST", "EjercicioIncompatibilidades", json={"fk_id_ejercicio": ej, "fk_id_limitacion": mundo["ninguna"]}))
        # reemplazo atomico: una lista invalida no borra lo que habia
        mal = mundo["como_admin"].pedir("POST", "rpc/definir_incompatibilidades", json={"p_ejercicio": ej, "p_items": [{"fk_id_limitacion": 999999}], "p_usuario": mundo["admin"]["id"]})
        assert mal.status_code >= 400
        assert len(servicio("GET", f"EjercicioIncompatibilidades?fk_id_ejercicio=eq.{ej}").json()) == 1
    finally:
        servicio("DELETE", f"EjercicioIncompatibilidades?fk_id_ejercicio=eq.{ej}")


# ------------------------------------------------------------------------------------- adherencia (HU-24)
def test_la_ultima_actividad_solo_devuelve_pacientes_que_quien_pregunta_puede_ver(mundo):
    p1, p2 = mundo["p1"]["id_paciente"], mundo["p2"]["id_paciente"]
    for p in (p1, p2):
        _crear("Registros", {"fk_id_paciente": p, "fk_id_ejercicio": mundo["ejercicio"], "repeticiones": 4,
                             "finalizado_en": "2026-03-04T15:00:00+00:00"})

    def consulta(quien):
        r = mundo[quien].pedir("POST", "rpc/ultima_actividad_de", json={"p_ids": [p1, p2]})
        assert r.status_code == 200, r.text
        return ids(r.json(), "fk_id_paciente")

    assert consulta("como_k1") == {p1} and consulta("como_k2") == {p2}      # cada kinesiologo, solo lo suyo
    assert consulta("como_p1") == {p1}                                       # el paciente, solo lo propio
    assert consulta("como_admin") == {p1, p2}
    assert Quien().pedir("POST", "rpc/ultima_actividad_de", json={"p_ids": [p1]}).status_code in (401, 403)
    fila = mundo["como_k1"].pedir("POST", "rpc/ultima_actividad_de", json={"p_ids": [p1]}).json()[0]
    assert fila["ultima"].startswith("2026-03-04T15:00:00")                  # un instante, no un dato clinico


# ------------------------------------------------------------------------------- anular (errores críticos de capa 8)
def test_anular_solo_lo_hace_el_kinesiologo_a_cargo_y_no_permite_tocar_nada_mas(mundo):
    from datetime import datetime, timedelta, timezone
    p1 = mundo["p1"]["id_paciente"]
    ahora = datetime.now(timezone.utc)
    obs = _crear("Observaciones", {"fk_id_paciente": p1, "fk_id_usuario": mundo["k1"]["id"], "texto": "Se queja del hombro"})
    reg = _crear("Registros", {"fk_id_paciente": p1, "fk_id_ejercicio": mundo["ejercicio"], "repeticiones": 9, "finalizado_en": "2026-03-05T15:00:00+00:00"})

    def anulacion(**cambios):
        return {"anulada_en": ahora.isoformat(), "anulada_por": mundo["k1"]["id"], "motivo_anulacion": "Era de otra persona", **cambios}

    def no_cambio(r):
        return r.status_code >= 400 or r.json() == []
    for tabla, fila, campo in (("Observaciones", obs, {"texto": "otra cosa"}), ("Registros", reg, {"repeticiones": 99})):
        ruta = f"{tabla}?id=eq.{fila['id']}"
        for quien in ("como_k2", "como_admin", "como_p1"):
            assert no_cambio(mundo[quien].pedir("PATCH", ruta, json=anulacion())), (tabla, quien)
        k1 = mundo["como_k1"]
        assert no_cambio(k1.pedir("PATCH", ruta, json=campo)), tabla                                             # no se edita
        assert no_cambio(k1.pedir("PATCH", ruta, json={**anulacion(), **campo})), tabla
        assert no_cambio(k1.pedir("PATCH", ruta, json=anulacion(anulada_por=mundo["k2"]["id"]))), tabla           # ni a nombre de otro
        assert no_cambio(k1.pedir("PATCH", ruta, json=anulacion(anulada_en=(ahora - timedelta(days=9)).isoformat()))), tabla
        assert no_cambio(k1.pedir("PATCH", ruta, json=anulacion(motivo_anulacion=" "))), tabla
        r = k1.pedir("PATCH", ruta, json=anulacion())
        assert r.status_code == 200 and r.json()[0]["motivo_anulacion"] == "Era de otra persona", r.text
        assert no_cambio(k1.pedir("PATCH", ruta, json={"anulada_en": None, "anulada_por": None, "motivo_anulacion": None})), tabla   # ni se deshace
        assert no_cambio(k1.pedir("DELETE", ruta)), tabla
    ultima = mundo["como_k1"].pedir("POST", "rpc/ultima_actividad_de", json={"p_ids": [p1]}).json()
    assert not [f for f in ultima if f["ultima"].startswith("2026-03-05")]
