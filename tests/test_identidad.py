"""HU-30: la identidad por peticion (JWT firmado y cliente de PostgREST); las politicas de la base van en test_integracion_rls."""

import jwt
import pytest
from pydantic import SecretStr

from app.repositories import Repositorio
from app.repositories import identidad as idm
from app.repositories.identidad import Identidad, cliente_para, emitir_jwt

SECRETO = "prueba" * 7                                 # relleno de prueba, no es un secreto


class _Ajustes:
    supabase_url = "http://127.0.0.1:54321/"
    supabase_anon_key = SecretStr("anon-de-prueba")
    supabase_jwt_secret = SecretStr(SECRETO)


def test_el_jwt_lleva_lo_que_leen_las_politicas_y_lo_que_exige_postgrest():
    token = emitir_jwt(Identidad(7, "Kinesiologo"), SECRETO)
    claims = jwt.decode(token, SECRETO, algorithms=["HS256"], audience="authenticated")
    assert claims["role"] == "authenticated" and claims["uid"] == 7 and claims["rol"] == "Kinesiologo"
    assert claims["pid"] is None and claims["sub"] == "7" and claims["exp"] - claims["iat"] == idm.TTL_SEGUNDOS


def test_la_persona_mayor_lleva_el_id_de_su_ficha():
    claims = jwt.decode(emitir_jwt(Identidad(9, "Paciente", 4), SECRETO), SECRETO, algorithms=["HS256"], audience="authenticated")
    assert claims["pid"] == 4 and claims["rol"] == "Paciente"


def test_el_jwt_vence_y_solo_vale_con_su_clave():
    token = emitir_jwt(Identidad(1, "Administrador"), SECRETO, ahora=1000, ttl=60)
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, SECRETO, algorithms=["HS256"], audience="authenticated")
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "otra-clave-otra-clave-otra-clave-00", algorithms=["HS256"], audience="authenticated",
                   options={"verify_exp": False})


def test_el_cliente_lleva_la_llave_anon_y_el_jwt_pero_nunca_la_clave_de_servicio():
    cliente = cliente_para(Identidad(7, "Kinesiologo"), _Ajustes)
    assert cliente.headers["apikey"] == "anon-de-prueba"
    assert cliente.headers["Authorization"].startswith("Bearer ey")
    assert "service" not in str(dict(cliente.headers)).lower()
    assert str(cliente.base_url) == "http://127.0.0.1:54321/rest/v1"


def test_sin_identidad_el_cliente_va_como_anon_sin_credenciales_de_usuario():
    cliente = cliente_para(None, _Ajustes)
    assert "Authorization" not in cliente.headers and cliente.headers["apikey"] == "anon-de-prueba"


def test_los_clientes_comparten_el_mismo_grupo_de_conexiones():
    a, b = cliente_para(Identidad(1, "Kinesiologo"), _Ajustes), cliente_para(Identidad(2, "Kinesiologo"), _Ajustes)
    assert a.session is b.session


def test_un_repositorio_con_cliente_inyectado_es_su_propio_servicio():
    repo = Repositorio(object())
    assert repo.como_servicio() is repo


def test_en_una_peticion_cada_identidad_tiene_un_cliente_y_se_reutiliza(app, monkeypatch):
    from flask_login import login_user, logout_user

    from app.models import Usuario
    monkeypatch.setattr(idm, "cliente_para", lambda identidad, ajustes: (identidad, object()))
    with app.test_request_context():
        assert idm.identidad_actual() is None
        anonimo = idm.cliente_de_la_peticion()
        assert anonimo[0] is None and idm.cliente_de_la_peticion() is anonimo
        login_user(Usuario(3, "k", "Kinesiologo", "K"))
        con_sesion = idm.cliente_de_la_peticion()
        assert con_sesion[0] == Identidad(3, "Kinesiologo", None) and idm.cliente_de_la_peticion() is con_sesion
        logout_user()
        assert idm.cliente_de_la_peticion()[0] is None


def test_fuera_de_una_peticion_no_hay_identidad():
    assert idm.identidad_actual() is None
