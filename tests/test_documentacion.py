"""HT-08: la documentacion tecnica no se queda atras del codigo (los eventos del canal, los documentos que la portada nombra)."""

import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(*ruta):
    with open(os.path.join(RAIZ, *ruta), encoding="utf-8") as f:
        return f.read()


def test_cada_evento_del_canal_esta_documentado():
    eventos = set(re.findall(r'@socketio\.on\("(\w+)"\)', leer("app", "socket_events.py")))
    emitidos = set(re.findall(r'emit\("(\w+)"', leer("app", "socket_events.py")))
    doc = leer("docs", "canal_tiempo_real.md")
    for evento in (eventos | emitidos) - {"connect", "disconnect"}:
        assert f"`{evento}`" in doc, f"el evento «{evento}» no esta en docs/canal_tiempo_real.md"
    assert "ConnectionRefusedError" in doc                                  # y la regla de conexion


def test_la_portada_explica_como_levantar_el_sistema_y_los_documentos_que_nombra_existen():
    portada = leer("README.md")
    for paso in ("supabase start", "descargar_modelo.sh", ".env.example", "python app.py", "docker compose up", "pytest"):
        assert paso in portada, paso
    for ruta in re.findall(r"`(docs/[\w./-]+\.md)`", portada):
        assert os.path.isfile(os.path.join(RAIZ, ruta)), f"la portada nombra {ruta}, que no existe"


def test_las_decisiones_de_arquitectura_empiezan_por_no_tocar_el_motor_y_explican_su_porque():
    doc = leer("docs", "decisiones_arquitectura.md")
    primera = doc.split("## 1.")[1].split("## 2.")[0]
    assert "no se modifica" in primera and "**Por qué.**" in primera and "SHA-256" in primera
    assert doc.count("**Por qué") >= 8


def test_las_variables_obligatorias_estan_en_el_ejemplo_de_entorno():
    ejemplo = leer(".env.example")
    for variable in ("FLASK_SECRET_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY", "SUPABASE_JWT_SECRET", "URL_PUBLICA"):
        assert variable in ejemplo, variable
