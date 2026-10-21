"""Auditoria de accesos: que se registra, que no, y la pantalla de consulta."""


from tests.conftest import CLAVES, KINE_A, KINE_B, login

SECRETOS = ("password", "clave", "contrasena", "csrf")


def eventos(fake_db, **filtros):
    return [e for e in fake_db.db.get("Auditoria", [])
            if all(e.get(k) == v for k, v in filtros.items())]


def ultimo(fake_db, **filtros):
    return eventos(fake_db, **filtros)[-1]


# ------------------------------------------------------------------ login
def test_login_correcto_queda_registrado(client, fake_db):
    assert login(client, "kinea", CLAVES["kinea"]).status_code == 302
    e = ultimo(fake_db, accion="auth.login")
    assert (e["resultado"], e["usuario_id"], e["username"], e["rol"]) == ("ok", KINE_A, "kinea", "Kinesiologo")
    assert e["metodo"] == "POST" and e["estado_http"] == 302


def test_login_fallido_registra_el_usuario_intentado_pero_nunca_la_contrasena(client, fake_db):
    login(client, "kinea", "contrasena-incorrecta-123")
    e = ultimo(fake_db, accion="auth.login")
    assert e["resultado"] == "fallido" and e["username"] == "kinea" and e["usuario_id"] is None
    assert not any(s in str(v).lower() for v in e.values() for s in ("contrasena-incorrecta",))


def test_login_de_usuario_inexistente_tambien_se_registra(client, fake_db):
    login(client, "no-existe", "x" * 10)
    assert ultimo(fake_db, accion="auth.login")["username"] == "no-existe"


def test_ver_la_pantalla_de_login_no_es_un_acceso(client, fake_db):
    client.get("/login")
    assert eventos(fake_db, accion="auth.login") == []


def test_login_bloqueado_por_el_limitador_queda_como_bloqueado(con_limite, client, fake_db):
    for _ in range(6):
        login(client, "kinea", "mala-clave-1")
    assert ultimo(fake_db, accion="auth.login")["resultado"] == "bloqueado"
    assert ultimo(fake_db, accion="auth.login")["estado_http"] == 429


def test_logout_registra_a_quien_cerro_sesion(login_as, fake_db):
    c = login_as("kinea")
    c.post("/logout")
    e = ultimo(fake_db, accion="auth.logout")
    assert e["username"] == "kinea" and e["usuario_id"] == KINE_A


# ---------------------------------------------------------- datos de pacientes
def test_abrir_una_ficha_registra_quien_y_que_paciente(login_as, fake_db):
    assert login_as("kinea").get("/paciente/1").status_code == 200
    e = ultimo(fake_db, accion="pacientes.ficha")
    assert (e["username"], e["paciente_id"], e["resultado"], e["metodo"]) == ("kinea", 1, "ok", "GET")
    assert e["ruta"] == "/paciente/1"


def test_acceso_denegado_a_paciente_ajeno_queda_registrado(login_as, fake_db):
    assert login_as("kineb").get("/paciente/1").status_code == 403
    e = ultimo(fake_db, accion="pacientes.ficha")
    assert (e["username"], e["paciente_id"], e["resultado"], e["estado_http"]) == ("kineb", 1, "denegado", 403)


def test_paciente_inexistente_queda_como_fallido(login_as, fake_db):
    login_as("kinea").get("/paciente/999")
    assert ultimo(fake_db, accion="pacientes.ficha")["resultado"] == "fallido"


def test_sesion_y_rutina_se_asocian_al_paciente_dueno(login_as, fake_db):
    c = login_as("kinea")
    c.get("/sesion/1/editar")
    assert ultimo(fake_db, accion="sesiones.editar")["paciente_id"] == 1
    c.get("/seleccionar_ejercicio/1")
    assert ultimo(fake_db, accion="rutinas.seleccionar_ejercicio")["paciente_id"] == 1


def test_sesion_ajena_denegada_queda_asociada_al_paciente_ajeno(login_as, fake_db):
    assert login_as("kinea").get("/sesion/2/editar").status_code == 403
    e = ultimo(fake_db, accion="sesiones.editar")
    assert e["paciente_id"] == 3 and e["resultado"] == "denegado"


def test_modificar_y_eliminar_quedan_registrados(login_as, fake_db):
    c = login_as("kinea")
    c.post("/paciente/2/eliminar")
    e = ultimo(fake_db, accion="pacientes.eliminar")
    assert (e["metodo"], e["paciente_id"], e["username"]) == ("POST", 2, "kinea")


def test_la_busqueda_no_guarda_el_texto_buscado(login_as, fake_db):
    login_as("kinea").get("/pacientes?q=Maria+Gonzalez")
    e = ultimo(fake_db, accion="pacientes.listar")
    assert "Maria" not in str(e) and "?" not in e["ruta"]


# ------------------------------------------------------------- que NO se guarda
def test_ningun_evento_contiene_contrasenas_ni_cuerpos_de_formulario(client, login_as, fake_db):
    login(client, "kinea", "UnaClaveSecreta123")
    c = login_as("admin")
    c.post("/perfil/contrasena", data={"actual": CLAVES["admin"], "nueva": "OtraClaveSecreta99",
                                       "confirmar": "OtraClaveSecreta99"})
    todo = str(fake_db.db["Auditoria"])
    for secreto in ("UnaClaveSecreta123", "OtraClaveSecreta99", CLAVES["admin"]):
        assert secreto not in todo


def test_archivos_estaticos_y_paginas_sin_datos_no_se_registran(login_as, client, fake_db):
    c = login_as("kinea")
    n = len(fake_db.db["Auditoria"])
    c.get("/static/css/tokens.css")
    c.get("/kinesiologo_main")
    c.get("/video_template")
    assert len(fake_db.db["Auditoria"]) == n


def test_cada_evento_trae_ip_y_hora_del_servidor(login_as, fake_db):
    login_as("kinea").get("/paciente/1")
    e = ultimo(fake_db, accion="pacientes.ficha")
    assert e["ip"] and e["estado_http"] == 200


# ------------------------------------------------------------ robustez
def test_si_la_auditoria_falla_la_peticion_sigue_funcionando(login_as, fake_db, monkeypatch, caplog):
    c = login_as("kinea")
    from app.repositories import get_repo

    def romper(self, evento):
        raise RuntimeError("base caida")
    monkeypatch.setattr(type(get_repo()), "registrar_auditoria", romper)
    with caplog.at_level("ERROR"):
        assert c.get("/paciente/1").status_code == 200
    assert "No se pudo registrar la auditoría" in caplog.text


# ------------------------------------------------------------ pantalla de consulta
def test_solo_el_administrador_ve_la_auditoria(login_as, client):
    assert login_as("kinea").get("/auditoria").status_code == 403
    assert client.get("/auditoria").status_code == 302  # sin sesion -> login


def test_intento_de_un_kinesiologo_de_ver_la_auditoria_queda_registrado(login_as, fake_db):
    login_as("kinea").get("/auditoria")
    e = ultimo(fake_db, accion="auditoria.listar")
    assert (e["username"], e["resultado"]) == ("kinea", "denegado")


def test_el_administrador_ve_los_eventos(login_as, fake_db):
    login_as("kinea").get("/paciente/1")
    html = login_as("admin").get("/auditoria").get_data(as_text=True)
    assert "Ver ficha de paciente" in html and "kinea" in html and "Paciente n.º 1" in html


def test_filtrar_por_usuario_y_paciente_y_resultado(login_as, fake_db):
    login_as("kinea").get("/paciente/1")
    login_as("kineb").get("/paciente/1")  # denegado
    admin = login_as("admin")
    por_usuario = admin.get(f"/auditoria?usuario={KINE_B}").get_data(as_text=True)
    assert "kineb" in por_usuario and "kinea" not in por_usuario
    denegados = admin.get("/auditoria?resultado=denegado").get_data(as_text=True)
    assert "Denegado" in denegados and "Mostrando 1 de 1" in denegados.replace("\n", " ").replace("  ", " ")
    assert "Aún no hay" not in admin.get("/auditoria?paciente=1").get_data(as_text=True)


def test_filtros_invalidos_se_ignoran_sin_romper(login_as):
    r = login_as("admin").get("/auditoria?usuario=abc&paciente=-3&resultado=xx&desde=ayer&pagina=zzz")
    assert r.status_code == 200


def test_paginacion(login_as, fake_db):
    for i in range(60):
        fake_db.db.setdefault("Auditoria", []).append({"id": 1000 + i, "ocurrido_en": f"2026-10-01T10:00:{i:02d}+00:00",
                                        "username": f"u{i}", "accion": "pacientes.ficha", "resultado": "ok",
                                        "estado_http": 200})
    admin = login_as("admin")
    pagina1 = admin.get("/auditoria").get_data(as_text=True)
    assert "Página 1 de 3" in pagina1 or "Página 1 de 4" in pagina1
    ultima = admin.get("/auditoria?pagina=999")
    assert ultima.status_code == 200  # pagina fuera de rango -> la ultima


def test_el_orden_es_del_mas_reciente_al_mas_antiguo(login_as, fake_db):
    fake_db.db.setdefault("Auditoria", []).extend([
        {"id": 1, "ocurrido_en": "2026-10-01T10:00:00+00:00", "username": "antiguo", "accion": "auth.logout", "resultado": "ok", "estado_http": 302},
        {"id": 2, "ocurrido_en": "2026-10-02T10:00:00+00:00", "username": "reciente", "accion": "auth.logout", "resultado": "ok", "estado_http": 302},
    ])
    html = login_as("admin").get("/auditoria").get_data(as_text=True)
    assert html.index("reciente") < html.index("antiguo")


def test_filtro_de_fechas_incluye_el_dia_final(login_as, fake_db):
    fake_db.db.setdefault("Auditoria", []).extend([
        {"id": 1, "ocurrido_en": "2026-10-05T15:00:00+00:00", "username": "dentro", "accion": "auth.logout", "resultado": "ok", "estado_http": 302},
        {"id": 2, "ocurrido_en": "2026-10-07T15:00:00+00:00", "username": "fuera", "accion": "auth.logout", "resultado": "ok", "estado_http": 302},
    ])
    html = login_as("admin").get("/auditoria?desde=2026-10-05&hasta=2026-10-05").get_data(as_text=True)
    assert "dentro" in html and "fuera" not in html


def test_la_auditoria_aparece_en_el_menu_solo_del_administrador(login_as):
    assert "Auditoría" in login_as("admin").get("/administrador_main").get_data(as_text=True)
    assert "/auditoria" not in login_as("kinea").get("/kinesiologo_main").get_data(as_text=True)
