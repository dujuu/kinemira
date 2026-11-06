"""HU-29: contrasenas derivadas con costo configurable y migracion de las heredadas en texto plano."""

import re

import pytest
from pydantic import ValidationError

from app import auth
from app.repositories import get_repo
from app.services import migracion_contrasenas
from app.settings import Settings
from tests.conftest import crear_usuario

ENTORNO = {"FLASK_SECRET_KEY": "x" * 40, "SUPABASE_URL": "http://localhost", "SUPABASE_SERVICE_ROLE_KEY": "k"}


def _ajustes(monkeypatch, **extra):
    for k, v in {**ENTORNO, **extra}.items():
        monkeypatch.setenv(k, str(v))
    return Settings(_env_file=None)


def test_el_costo_por_defecto_es_el_minimo_de_owasp(monkeypatch):
    monkeypatch.delenv("PASSWORD_SCRYPT_N", raising=False)
    s = _ajustes(monkeypatch)
    assert (s.password_scrypt_n, s.password_scrypt_r, s.password_scrypt_p) == (2**17, 8, 1)


@pytest.mark.parametrize("n", ["1000", "513", "100"])
def test_costo_que_no_es_potencia_de_dos_se_rechaza(monkeypatch, n):
    with pytest.raises(ValidationError):
        _ajustes(monkeypatch, PASSWORD_SCRYPT_N=n)


def test_costo_que_excede_la_memoria_de_werkzeug_se_rechaza(monkeypatch):
    with pytest.raises(ValidationError):
        _ajustes(monkeypatch, PASSWORD_SCRYPT_N=2**18)


def test_el_valor_guardado_lleva_el_costo_configurado_y_una_sal_distinta_cada_vez():
    a, b = auth.hash_password("abc12345"), auth.hash_password("abc12345")
    assert a.startswith("scrypt:1024:8:1$") and a != b
    assert "abc12345" not in a
    assert re.fullmatch(r"scrypt:1024:8:1\$[^$]+\$[0-9a-f]{128}", a)


def test_un_valor_con_costo_menor_se_actualiza_al_ingresar():
    from werkzeug.security import generate_password_hash
    viejo = generate_password_hash("abc12345", method="scrypt:512:8:1")
    ok, nuevo = auth.verify_and_upgrade(viejo, "abc12345")
    assert ok and nuevo.startswith("scrypt:1024:8:1$")


def test_migrar_deriva_las_claves_en_texto_plano_y_obliga_a_cambiarlas(app, fake_db):
    crear_usuario(fake_db, "vieja", "vieja12345", legado=True)
    repo = get_repo()
    assert "vieja" in [u["username"] for u in migracion_contrasenas.pendientes(repo)]
    resultado = migracion_contrasenas.migrar(repo)
    assert "vieja" in resultado["migradas"]
    fila = fake_db.usuario("vieja")
    assert auth.is_hashed(fila["password"]) and auth.check_password(fila["password"], "vieja12345")
    assert fila["debe_cambiar_password"] is True
    assert migracion_contrasenas.pendientes(repo) == []


def test_migrar_en_simulacion_no_modifica_nada(app, fake_db):
    resultado = migracion_contrasenas.migrar(get_repo(), simular=True)
    assert resultado["migradas"] == ["legado"]
    assert fake_db.usuario("legado")["password"] == "legado123"


def test_una_cuenta_sin_clave_queda_inutilizable_hasta_que_el_administrador_asigne_una(app, fake_db):
    fila = crear_usuario(fake_db, "vacia", legado=True)
    fila["password"] = ""
    resultado = migracion_contrasenas.migrar(get_repo())
    assert "vacia" in resultado["sin_clave"]
    guardada = fake_db.usuario("vacia")
    assert auth.is_hashed(guardada["password"]) and guardada["debe_cambiar_password"] is True


def test_el_comando_informa_sin_mostrar_ninguna_clave(app, fake_db):
    corredor = app.test_cli_runner()
    r = corredor.invoke(args=["migrar-contrasenas", "--simular"])
    assert r.exit_code == 0 and "Pendientes: 1 (legado)" in r.output and "legado123" not in r.output
    assert fake_db.usuario("legado")["password"] == "legado123"
    r = corredor.invoke(args=["migrar-contrasenas"])
    assert r.exit_code == 0 and "Migradas: 1" in r.output and "legado123" not in r.output
    assert auth.is_hashed(fake_db.usuario("legado")["password"])
