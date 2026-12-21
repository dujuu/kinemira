"""V3 (integridad): se ATACA el acceso a los videos (ver, reproducir, descargar), su auditoria y la casilla de autorizacion.

Todo con el doble en memoria y HTTP real (cliente de Flask): lo que decide la APLICACION. Lo que decide la BASE (politica de fila de
``Grabaciones`` y quien puede mover ``Pacientes.autoriza_video``) esta en ``tests/test_integracion_integridad_acceso.py``, contra
Postgres y Storage reales. Aqui tambien vive la guarda que lee la migracion (``kmr_grabaciones_leer`` no puede abrirse al administrador).

Convenciones del protocolo: ``xfail(strict=True)`` con «DEFECTO: ...» para lo que esta mal y «LIMITE: ...» para lo conocido y aceptado;
si algun dia se arregla, la prueba pasa a XPASS y falla (strict) para que alguien quite la marca.
"""

import copy
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.repositories import Repositorio
from app.services import almacen_video, historial
from tests.conftest import KINE_A, PACIENTE_USUARIO, datos_de_pagina, texto
from tests.test_csrf import entrar, token_de

SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
SESION_2 = "0b9d4f6a-1e2c-4a3b-8c7d-5e6f7a8b9c0d"
WEBM = b"\x1a\x45\xdf\xa3" + bytes(range(256)) * 4                      # 1028 bytes, cada posicion distinguible
MP4 = b"\x00\x00\x00\x18ftypisom" + bytes(range(256)) * 2
RUTAS = ("/grabaciones/{id}", "/grabaciones/{id}/archivo", "/grabaciones/{id}/descargar")
ACCIONES = ("grabaciones.ver", "grabaciones.archivo", "grabaciones.descargar")
FORMULARIO = {"nombrePaciente": "María González", "fechaNacimiento": "1948-03-14", "genero": "femenino", "fkIdLimitacion": "7",
              "vision": "normal", "audicion": "normal"}


def _ahora():
    return datetime.now(timezone.utc)


def _sembrar(fake_db, almacen, *, id=1, paciente=1, ejercicio=9, sesion=SESION, creado=None, vence=None, datos=WEBM, mime="video/webm"):
    """Una grabacion ya guardada (fila + archivo). Por defecto: hecha hace 4 dias, vence en 10."""
    creado = creado or _ahora() - timedelta(days=4)
    vence = vence or creado + timedelta(days=14)
    ruta = almacen_video.ruta_de(paciente, sesion, mime)
    almacen.archivos[ruta] = (datos, mime)
    fila = {"id": id, "fk_id_paciente": paciente, "fk_id_usuario": PACIENTE_USUARIO, "fk_id_ejercicio": ejercicio, "sesion_camara": sesion,
            "ruta": ruta, "mime": mime, "bytes": len(datos), "duracion": 75.0, "creado_en": creado.isoformat(), "eliminar_en": vence.isoformat()}
    fake_db.rows("Grabaciones").append(fila)
    return fila


def _eventos(fake_db, *acciones):
    return [e for e in fake_db.rows("Auditoria") if not acciones or e["accion"] in acciones]


def _paciente(fake_db, id_=1):
    return next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_)


def _huella(r):
    """Las cabeceras de una respuesta menos lo que cambia en cada peticion (la cookie de sesion y el nonce de la CSP)."""
    return " ".join(f"{k}={re.sub(r'nonce-[A-Za-z0-9_-]+', 'nonce-X', v)}" for k, v in sorted(r.headers.items()) if k.lower() != "set-cookie")


@pytest.fixture
def video(fake_db, almacen_fake):
    return _sembrar(fake_db, almacen_fake)


@pytest.fixture
def actores(app, kine_a, kine_b, admin, login_as, client):
    """Un cliente ya autenticado por rol sobre la grabacion 1 (del paciente 1, de ``kinea``): dueño, otro kinesiologo, administrador,
    la propia persona mayor y alguien sin sesion."""
    return {"dueño": kine_a, "kine_ajeno": kine_b, "administrador": admin, "persona_mayor": login_as("paciente"), "anonimo": client}


NO_DUEÑOS = ("kine_ajeno", "administrador", "persona_mayor")
# La persona mayor no tiene sesion en la zona del personal (app/zonas.py): sus pedidos a estas rutas llegan como anonimos y van al login.
# Es mas estricto que el 404 de antes: tampoco se llega a decidir si el video existe.
def _estado_de(quien, estado):
    return 302 if quien == "persona_mayor" else estado


# =================================================================================================================== (a) quien entra
@pytest.mark.parametrize("ruta", RUTAS)
@pytest.mark.parametrize("quien", NO_DUEÑOS)
def test_nadie_que_no_sea_su_kinesiologo_recibe_nada_ni_un_byte(actores, video, quien, ruta):
    r = actores[quien].get(ruta.format(id=1))
    assert r.status_code == _estado_de(quien, 404) and WEBM not in r.data and video["ruta"] not in texto(r)
    assert "Content-Disposition" not in r.headers


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_sesion_siempre_al_login_sin_bytes(actores, video, ruta):
    r = actores["anonimo"].get(ruta.format(id=1))
    assert r.status_code == 302 and r.headers["Location"].startswith("/login") and WEBM not in r.data
    assert r.headers["Location"].startswith("/login?next=")          # solo la ruta de vuelta, nada del video


@pytest.mark.parametrize("ruta", RUTAS)
def test_el_dueño_si_entra_y_lo_que_recibe_es_exactamente_el_archivo(actores, video, ruta):
    r = actores["dueño"].get(ruta.format(id=1))
    assert r.status_code == 200
    if ruta.endswith(("archivo", "descargar")):
        assert r.data == WEBM and int(r.headers["Content-Length"]) == len(WEBM)


# Ids que NO pueden ser ninguna fila: nadie (ni el dueño) recibe 200, y jamas un 500 (la base fallaria con un id fuera de bigint).
IDS_IMPOSIBLES = ["0", "-1", "-9223372036854775808", "9223372036854775807", "9223372036854775808", "99999999999999999999999999999999",
                  "abc", "1.5", "1e0", "+1", "%20", "1%20", "1;2", "1,2", "1%00", "1%2F..", "%2e%2e", "NaN", "٣" * 40, "1" * 5000]


@pytest.mark.parametrize("sufijo", ("", "/archivo", "/descargar"))
@pytest.mark.parametrize("quien", ("dueño", "kine_ajeno", "administrador", "persona_mayor"))
@pytest.mark.parametrize("id_", IDS_IMPOSIBLES, ids=[i[:12] for i in IDS_IMPOSIBLES])
def test_ids_negativos_enormes_o_raros_son_404_nunca_500(actores, video, quien, id_, sufijo):
    r = actores[quien].get(f"/grabaciones/{id_}{sufijo}")
    # Un numero que ni siquiera es una direccion valida no llega a la vista: 404 para todos; la persona mayor, si llega, va al login.
    assert (r.status_code in (302, 404) if quien == "persona_mayor" else r.status_code == 404) and WEBM not in r.data


@pytest.mark.parametrize("id_", IDS_IMPOSIBLES, ids=[i[:12] for i in IDS_IMPOSIBLES])
def test_ids_raros_sin_sesion_van_al_login_no_a_un_error(actores, video, id_):
    assert actores["anonimo"].get(f"/grabaciones/{id_}/archivo").status_code in (302, 404)


@pytest.mark.parametrize("ruta", ["/grabaciones/1/", "/Grabaciones/1", "/grabaciones/1/archivo/", "/grabaciones//1", "/grabaciones/1//archivo",
                                  "/grabaciones/1/archivo/../descargar/", "/grabaciones/1/../2/archivo", "/grabaciones/1/archivo.webm",
                                  "/grabaciones/1/ARCHIVO", "/grabaciones/archivo", "/grabaciones/1/archivo%2f..%2f..%2fetc%2fpasswd"])
def test_variantes_de_la_direccion_no_sirven_nada(actores, video, ruta):
    for quien in ("dueño", "kine_ajeno", "administrador", "persona_mayor"):
        r = actores[quien].get(ruta)
        assert r.status_code in (404, 308) and WEBM not in r.data, (quien, ruta, r.status_code)


@pytest.mark.parametrize("alias", ["01", "0001", "%D9%A1"])         # «01» y el digito arabe «١» llegan al mismo id 1
def test_las_otras_escrituras_del_mismo_numero_no_esquivan_nada(actores, fake_db, video, alias):
    assert actores["dueño"].get(f"/grabaciones/{alias}/archivo").data == WEBM          # es el mismo recurso
    for quien in NO_DUEÑOS:
        assert actores[quien].get(f"/grabaciones/{alias}/archivo").status_code == _estado_de(quien, 404)
    assert actores["anonimo"].get(f"/grabaciones/{alias}/archivo").status_code == 302
    ajeno = [e for e in _eventos(fake_db, "grabaciones.archivo") if e["username"] == "kineb"]
    assert ajeno and ajeno[-1]["paciente_id"] == 1                      # y la auditoria sigue anotando de quien era el video


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
@pytest.mark.parametrize("quien", ("dueño", "kine_ajeno", "administrador"))
def test_ningun_otro_metodo_modifica_ni_borra_nada(actores, fake_db, almacen_fake, video, quien, metodo):
    antes = (copy.deepcopy(fake_db.rows("Grabaciones")), dict(almacen_fake.archivos))
    for ruta in RUTAS:
        assert getattr(actores[quien], metodo)(ruta.format(id=1)).status_code == 405
    assert (fake_db.rows("Grabaciones"), almacen_fake.archivos) == antes and not almacen_fake.borrados


@pytest.mark.parametrize("ruta", RUTAS)
@pytest.mark.parametrize("quien", NO_DUEÑOS)
def test_un_id_ajeno_no_se_distingue_de_uno_que_no_existe(actores, video, quien, ruta):
    """Si «existe pero no es tuyo» respondiera distinto de «no existe», cambiar el numero serviria para descubrir videos."""
    ajena = actores[quien].get(ruta.format(id=1))
    inexistente = actores[quien].get(ruta.format(id=424242))
    if quien == "persona_mayor":          # anonima en la zona del personal: las dos van al mismo login, sin decir nada del video
        assert ajena.status_code == inexistente.status_code == 302
        assert ajena.headers["Location"] == inexistente.headers["Location"].replace("424242", "1") or "/login" in ajena.headers["Location"]
        return
    assert ajena.status_code == inexistente.status_code == 404
    assert _huella(ajena) == _huella(inexistente) and ajena.data.count(b"<") > 0
    assert datos_de_pagina(ajena)["props"] == datos_de_pagina(inexistente)["props"]


@pytest.mark.parametrize("ruta", RUTAS)
def test_si_el_paciente_pasa_a_otro_kinesiologo_el_acceso_pasa_con_el(actores, fake_db, video, ruta):
    assert actores["dueño"].get(ruta.format(id=1)).status_code == 200 and actores["kine_ajeno"].get(ruta.format(id=1)).status_code == 404
    _paciente(fake_db)["fk_id_kinesiologo"] = 3                                                    # kineb
    assert actores["dueño"].get(ruta.format(id=1)).status_code == 404                              # el anterior ya no entra
    assert actores["kine_ajeno"].get(ruta.format(id=1)).status_code == 200                         # y el nuevo si


@pytest.mark.parametrize("ruta", RUTAS)
def test_una_grabacion_con_su_paciente_dado_de_baja_no_se_sirve_a_nadie(actores, fake_db, video, ruta):
    _paciente(fake_db)["activo"] = False
    for quien in ("dueño", "kine_ajeno", "administrador", "persona_mayor"):
        r = actores[quien].get(ruta.format(id=1))
        assert r.status_code in (404, 302) and WEBM not in r.data, quien            # la cuenta de la persona mayor de una ficha dada de baja deja de valer (302 al login)


@pytest.mark.parametrize("ruta", RUTAS)
def test_una_grabacion_vencida_solo_revela_su_existencia_a_su_kinesiologo(actores, fake_db, almacen_fake, ruta):
    _sembrar(fake_db, almacen_fake, creado=_ahora() - timedelta(days=15), vence=_ahora() - timedelta(seconds=1))
    assert actores["dueño"].get(ruta.format(id=1)).status_code == 410
    for quien in NO_DUEÑOS:
        assert actores[quien].get(ruta.format(id=1)).status_code == _estado_de(quien, 404), quien       # 410 a un ajeno confirmaria que el video existio
    assert actores["anonimo"].get(ruta.format(id=1)).status_code == 302


# ================================================================================================================== (b) lo vencido
@pytest.mark.parametrize("ruta", RUTAS)
def test_el_borde_exacto_de_la_vigencia_en_las_tres_rutas(actores, fake_db, almacen_fake, monkeypatch, ruta):
    import app.blueprints.grabaciones as modulo
    instante = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)
    _sembrar(fake_db, almacen_fake, creado=instante - timedelta(days=14), vence=instante)
    esperado = ((instante - timedelta(microseconds=1), 200), (instante, 410), (instante + timedelta(microseconds=1), 410))
    for ahora, estado in esperado:
        monkeypatch.setattr(modulo, "_ahora", lambda ahora=ahora: ahora)
        assert actores["dueño"].get(ruta.format(id=1)).status_code == estado, (ahora, ruta)


@pytest.mark.parametrize("eliminar_en, vigente", [
    ("2026-11-29T00:30:00+00:00", True),        # 21:30 en Chile, pero 00:30Z: aun vigente (como TEXTO «…29…» tambien lo seria)
    ("2026-11-28T21:30:00-03:00", True),        # el mismo instante escrito en hora de Chile: como TEXTO «…28T21» < «…28T23» parecería vencido
    ("2026-11-28T23:30:00+05:00", False),       # 18:30Z: vencido, aunque como texto «…23:30» > «…23:00» parecería vigente
    ("2026-11-28T22:59:59.999999+00:00", False),
    ("2026-11-28T23:00:00.000001Z", True),
    ("2026-11-28T23:00:00Z", False),            # justo ahora
    ("2026-11-28T23:00:00", False),             # sin zona = UTC, y es justo ahora
    ("2026-11-28 23:00:01", True),               # separador con espacio (asi lo escribe Postgres) y sin zona
    ("infinity", False), ("-infinity", False), ("", False), (None, False), ("mañana", False), (12345, False), ("0000-00-00", False),
])
def test_la_vigencia_se_decide_por_instantes_y_ante_la_duda_no_se_sirve(actores, fake_db, almacen_fake, monkeypatch, eliminar_en, vigente):
    import app.blueprints.grabaciones as modulo
    monkeypatch.setattr(modulo, "_ahora", lambda: datetime(2026, 11, 28, 23, 0, tzinfo=timezone.utc))
    fila = _sembrar(fake_db, almacen_fake, creado=datetime(2026, 11, 20, tzinfo=timezone.utc), vence=datetime(2026, 12, 1, tzinfo=timezone.utc))
    fila["eliminar_en"] = eliminar_en
    for ruta in RUTAS:
        assert actores["dueño"].get(ruta.format(id=1)).status_code == (200 if vigente else 410), (eliminar_en, ruta)


def test_ver_un_video_vencido_no_lo_purga_ni_lo_toca(actores, fake_db, almacen_fake):
    fila = _sembrar(fake_db, almacen_fake, creado=_ahora() - timedelta(days=15), vence=_ahora() - timedelta(hours=1))
    for ruta in RUTAS:
        assert actores["dueño"].get(ruta.format(id=1)).status_code == 410
    assert fake_db.rows("Grabaciones") == [fila] and fila["ruta"] in almacen_fake.archivos and not almacen_fake.borrados


# ============================================================================================ (c) Range, tipo, nosniff, nombre de descarga
def _cabeceras_seguras(r, tipo="video/webm"):
    assert r.headers["Content-Type"] == tipo
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "private, no-store"
    assert "Set-Cookie" not in r.headers and "Access-Control-Allow-Origin" not in r.headers and "ETag" not in r.headers


@pytest.mark.parametrize("rango, desde, hasta", [("bytes=0-0", 0, 0), ("bytes=0-", 0, 1027), ("bytes=1027-", 1027, 1027), ("bytes=1027-1027", 1027, 1027),
                                                 ("bytes=10-19", 10, 19), ("bytes=-1", 1027, 1027), ("bytes=-1028", 0, 1027),
                                                 ("bytes=1000-99999999999999999999999", 1000, 1027), ("bytes=0-1027", 0, 1027)])
@pytest.mark.parametrize("ruta", ("/grabaciones/1/archivo", "/grabaciones/1/descargar"))
def test_range_valido_da_206_con_exactamente_esos_bytes_y_las_mismas_cabeceras(actores, video, ruta, rango, desde, hasta):
    r = actores["dueño"].get(ruta, headers={"Range": rango})
    assert r.status_code == 206 and r.data == WEBM[desde:hasta + 1]
    assert r.headers["Content-Range"] == f"bytes {desde}-{hasta}/{len(WEBM)}" and int(r.headers["Content-Length"]) == hasta - desde + 1
    _cabeceras_seguras(r)


@pytest.mark.parametrize("rango", ["bytes=1028-", "bytes=5000-6000", "bytes=-0", "bytes=5-2", "bytes=abc", "bytes=", "bytes=-", "bytes=--1", "bytes=0-1,5-6",
                                   "bytes=0-0,0-0,0-0,0-0", "items=0-5", "bytes=1e3-", "bytes=-99999999999999999999999", "bytes=0 -5", "BYTES=0-5",
                                   "bytes=" + "0-1," * 200 + "5-6", "bytes=\x00-5"])
def test_range_invalido_nunca_da_500_ni_mas_que_el_archivo(actores, video, rango):
    r = actores["dueño"].get("/grabaciones/1/archivo", headers={"Range": rango})
    assert r.status_code in (200, 206, 416) and len(r.data) <= len(WEBM)
    assert r.data == b"" or WEBM.startswith(r.data) or r.data in WEBM or r.status_code == 416      # nada que no sea parte del archivo
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["Cache-Control"].endswith("no-store")
    if r.status_code == 416:
        assert WEBM not in r.data and r.headers["Content-Range"] == f"bytes */{len(WEBM)}"


@pytest.mark.parametrize("quien", NO_DUEÑOS)
@pytest.mark.parametrize("rango", ["bytes=0-9", "bytes=0-", "bytes=-5", "bytes=99999-", "bytes=abc"])
def test_el_range_no_salta_ninguna_comprobacion(actores, video, quien, rango):
    for ruta in ("/grabaciones/1/archivo", "/grabaciones/1/descargar"):
        r = actores[quien].get(ruta, headers={"Range": rango})
        assert r.status_code == _estado_de(quien, 404) and "Content-Range" not in r.headers and WEBM[:10] not in r.data


def test_sin_validadores_no_hay_304_ni_etag_que_un_cache_pueda_reusar(actores, video):
    for cabecera in ({"If-Modified-Since": "Sat, 01 Jan 2050 00:00:00 GMT"}, {"If-None-Match": "*"}, {"If-Range": "x", "Range": "bytes=0-4"},
                     {"If-Unmodified-Since": "Mon, 01 Jan 2001 00:00:00 GMT"}):
        r = actores["dueño"].get("/grabaciones/1/archivo", headers=cabecera)
        assert r.status_code in (200, 206, 412) and "ETag" not in r.headers and "Last-Modified" not in r.headers, cabecera
        assert r.headers["Cache-Control"] == "private, no-store" or r.status_code == 412


@pytest.mark.parametrize("ruta", ("/grabaciones/{id}/archivo", "/grabaciones/{id}/descargar"))
@pytest.mark.parametrize("mime, datos, tipo", [("video/webm", WEBM, "video/webm"), ("video/mp4", MP4, "video/mp4"),
                                               ("Video/WebM; codecs=vp9", WEBM, "video/webm"), (" VIDEO/MP4 ;codecs=avc1", MP4, "video/mp4")])
def test_el_tipo_es_siempre_el_de_la_fila_normalizado_y_nunca_el_de_la_peticion(actores, fake_db, almacen_fake, ruta, mime, datos, tipo):
    fila = _sembrar(fake_db, almacen_fake, datos=datos, mime="video/webm" if datos is WEBM else "video/mp4")
    fila["mime"] = mime
    hostil = {"Accept": "text/html", "Content-Type": "text/html", "X-Content-Type": "text/html", "Content-Disposition": "inline"}
    r = actores["dueño"].get(ruta.format(id=1) + "?mime=text/html&type=text/html&download=0&inline=1&filename=x.html", headers=hostil)
    assert r.status_code == 200
    _cabeceras_seguras(r, tipo)
    assert ("attachment" in r.headers["Content-Disposition"]) == ruta.endswith("descargar")


@pytest.mark.parametrize("mime", ["text/html", "image/svg+xml", "application/javascript", "video/x-matroska", "", None, "video/", "video/webm/../html"])
def test_una_fila_con_un_tipo_que_no_es_video_no_se_sirve_nunca(actores, video, mime):
    video["mime"] = mime
    for ruta in ("/grabaciones/1/archivo", "/grabaciones/1/descargar"):
        r = actores["dueño"].get(ruta)
        assert r.status_code == 404 and WEBM not in r.data


def test_el_contenido_que_no_es_video_se_sirve_como_video_y_con_nosniff(actores, fake_db, almacen_fake):
    """Aunque alguien lograra guardar HTML con tipo de video (la subida lo impide con la cabecera de archivo), el navegador no lo interpreta."""
    html = b"<html><script>alert(1)</script></html>"
    _sembrar(fake_db, almacen_fake, datos=html)
    for ruta in ("/grabaciones/1/archivo", "/grabaciones/1/descargar"):
        r = actores["dueño"].get(ruta)
        assert r.data == html and r.headers["Content-Type"] == "video/webm" and r.headers["X-Content-Type-Options"] == "nosniff"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"] and r.headers["X-Frame-Options"] == "DENY"


NOMBRE = re.compile(r"video-paciente-\d+-ejercicio-\d+-\d{4}-\d{2}-\d{2}\.(webm|mp4)")


def test_el_nombre_de_descarga_no_lleva_ningun_texto_de_nadie(actores, fake_db, almacen_fake):
    hostil = 'x"; filename*=UTF-8\'\'evil.html\r\nSet-Cookie: a=b; ../../é<script>'
    _sembrar(fake_db, almacen_fake, paciente=1, sesion=SESION)
    _paciente(fake_db)["nombre_completo"] = hostil
    next(e for e in fake_db.rows("Ejercicios") if e["id"] == 9)["nombre"] = hostil
    fake_db.rows("Usuarios")[1]["nombre_completo"] = hostil
    r = actores["dueño"].get("/grabaciones/1/descargar")
    cabecera = r.headers["Content-Disposition"]
    assert re.fullmatch(r"attachment; filename=" + NOMBRE.pattern, cabecera), cabecera
    assert not any(c in cabecera for c in ('"', "\r", "\n", "*", "/", ";" + hostil[:3]))
    assert "Set-Cookie" not in r.headers and "evil" not in str(r.headers)


@pytest.mark.parametrize("extra", ["video/mp4", "video/webm"])
def test_el_nombre_de_descarga_usa_la_extension_del_tipo_permitido(actores, fake_db, almacen_fake, extra):
    _sembrar(fake_db, almacen_fake, mime=extra, datos=MP4 if extra == "video/mp4" else WEBM)
    cabecera = actores["dueño"].get("/grabaciones/1/descargar").headers["Content-Disposition"]
    assert cabecera.endswith("." + almacen_video.EXTENSIONES[extra]) and NOMBRE.search(cabecera)


def test_ninguna_cabecera_ni_pagina_deja_ver_la_ruta_del_almacen_ni_la_sesion_ni_quien_grabo(actores, video):
    secretos = (video["ruta"], video["sesion_camara"], "fk_id_usuario", "sesion_camara")
    for ruta in RUTAS:
        r = actores["dueño"].get(ruta.format(id=1))
        visible = texto(r) if ruta.count("/") == 2 else str(r.headers)
        assert not any(s in visible for s in secretos), (ruta, [s for s in secretos if s in visible])
    props = datos_de_pagina(actores["dueño"].get("/grabaciones/1"))["props"]["grabacion"]
    assert set(props) == {"id", "id_paciente", "paciente", "ejercicio", "creado_en", "duracion", "elimina"}


def test_el_archivo_no_se_ofrece_a_otros_sitios(actores, video):
    r = actores["dueño"].get("/grabaciones/1/archivo", headers={"Origin": "https://evil.example", "Referer": "https://evil.example/x"})
    assert r.status_code == 200 and not [h for h, _ in r.headers if h.lower().startswith("access-control")]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert actores["dueño"].options("/grabaciones/1/archivo", headers={"Origin": "https://evil.example",
                                                                         "Access-Control-Request-Method": "GET"}).headers.get("Access-Control-Allow-Origin") is None


# ============================================================================================================= (d) la auditoria
@pytest.mark.parametrize("ruta, accion", list(zip(RUTAS, ACCIONES)))
def test_cada_acceso_queda_registrado_y_el_del_dueño_o_de_otro_kinesiologo_con_su_paciente(actores, fake_db, video, ruta, accion):
    esperado = {"dueño": ("kinea", 200, "ok", 1), "kine_ajeno": ("kineb", 404, "fallido", 1),
                "administrador": ("admin", 404, "fallido", None), "persona_mayor": (None, 302, "ok", None)}   # sin sesion en la zona del personal: pedido anonimo que va al login
    for quien, (usuario, estado, resultado, paciente) in esperado.items():
        antes = len(_eventos(fake_db, accion))
        actores[quien].get(ruta.format(id=1))
        eventos = _eventos(fake_db, accion)
        assert len(eventos) == antes + 1, quien
        e = eventos[-1]
        assert (e["username"], e["estado_http"], e["resultado"], e["paciente_id"], e["metodo"]) == (usuario, estado, resultado, paciente, "GET"), quien
        assert (e["rol"] or usuario is None) and e["ruta"] == ruta.format(id=1) and e["ip"]            # y la ruta lleva el numero: de ahi se llega al paciente


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): el intento del administrador o de la persona mayor se rechaza por rol ANTES de marcar el paciente: queda sin paciente_id (solo la ruta con el numero)")
@pytest.mark.parametrize("quien", ("administrador", "persona_mayor"))
@pytest.mark.parametrize("ruta, accion", list(zip(RUTAS, ACCIONES)))
def test_el_intento_del_administrador_o_de_la_persona_mayor_tambien_queda_con_su_paciente(actores, fake_db, video, quien, ruta, accion):
    actores[quien].get(ruta.format(id=1))
    assert _eventos(fake_db, accion)[-1]["paciente_id"] == 1


def test_cada_peticion_range_es_un_evento_aparte(actores, fake_db, video):
    for rango in ("bytes=0-9", "bytes=10-19", "bytes=5000-", "bytes=-5"):
        actores["dueño"].get("/grabaciones/1/archivo", headers={"Range": rango})
    estados = [e["estado_http"] for e in _eventos(fake_db, "grabaciones.archivo")]
    assert estados == [206, 206, 416, 206] and {e["paciente_id"] for e in _eventos(fake_db, "grabaciones.archivo")} == {1}


def test_la_auditoria_no_guarda_parametros_ni_cuerpos_ni_la_ruta_del_almacen(actores, fake_db, video):
    actores["dueño"].get("/grabaciones/1/archivo?token=SECRETO123&q=Maria", headers={"Range": "bytes=0-9"})
    actores["kine_ajeno"].get("/grabaciones/1/descargar?x=SECRETO123")
    for e in _eventos(fake_db, *ACCIONES):
        assert "SECRETO123" not in str(e) and "?" not in e["ruta"] and video["ruta"] not in str(e) and video["sesion_camara"] not in str(e)


def test_un_id_inexistente_se_audita_sin_inventar_un_paciente(actores, fake_db, video):
    actores["kine_ajeno"].get("/grabaciones/424242")
    (e,) = _eventos(fake_db, "grabaciones.ver")
    assert (e["username"], e["estado_http"], e["paciente_id"]) == ("kineb", 404, None)


def test_un_barrido_de_ids_deja_un_rastro_por_intento(actores, fake_db, video):
    """Un kinesiologo que prueba numeros uno por uno queda registrado intento por intento, y el que acierta con uno ajeno queda con el paciente."""
    for n in range(1, 31):
        actores["kine_ajeno"].get(f"/grabaciones/{n}/archivo")
    eventos = [e for e in _eventos(fake_db, "grabaciones.archivo") if e["username"] == "kineb"]
    assert len(eventos) == 30 and {e["estado_http"] for e in eventos} == {404}
    assert [e["paciente_id"] for e in eventos if e["ruta"] == "/grabaciones/1/archivo"] == [1]      # el unico acierto delata de quien era


@pytest.mark.xfail(strict=True, reason="LIMITE: HEAD y OPTIONS no se auditan (auditoria._METODOS_IGNORADOS); un HEAD del dueño o de un ajeno no deja rastro")
@pytest.mark.parametrize("quien", ("dueño", "kine_ajeno"))
def test_un_head_tambien_queda_en_la_auditoria(actores, fake_db, video, quien):
    antes = len(_eventos(fake_db, "grabaciones.archivo"))
    r = actores[quien].head("/grabaciones/1/archivo")
    assert r.status_code in (200, 404) and r.data == b""
    assert len(_eventos(fake_db, "grabaciones.archivo")) == antes + 1


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): un anonimo rebotado al login queda en la auditoria como resultado «ok» (302), sin usuario ni paciente")
def test_un_intento_sin_sesion_no_queda_como_correcto(actores, fake_db, video):
    actores["anonimo"].get("/grabaciones/1/archivo")
    (e,) = _eventos(fake_db, "grabaciones.archivo")
    assert e["username"] is None and e["resultado"] != "ok"


@pytest.mark.xfail(strict=True, reason="DEFECTO (Menor): registrar_cambio anota estado_http=200 en un cambio que la peticion termina con 302")
def test_el_evento_de_cambio_de_autorizacion_dice_el_estado_real_de_la_respuesta(kine_a, fake_db):
    r = kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": "y"})
    assert r.status_code == 302
    (e,) = _eventos(fake_db, "pacientes.video_autorizado")
    assert e["estado_http"] == 302


@pytest.mark.xfail(strict=True, reason="LIMITE (Importante, de diseno): el administrador ve la clave temporal al restablecer la cuenta del kinesiologo; "
                                       "entrando con ella ve los videos de sus pacientes y en la auditoria queda como el kinesiologo")
def test_el_administrador_no_llega_al_video_restableciendo_la_clave_del_kinesiologo(app, admin, video, fake_db):
    respuesta = admin.post(f"/usuarios/{KINE_A}/restablecer")
    clave = datos_de_pagina(respuesta)["props"]["clave_temporal"]                  # la ve el administrador, en pantalla
    suplantado = app.test_client()
    assert suplantado.post("/login", data={"nombreUsuario": "kinea", "password": clave}).status_code == 302
    assert suplantado.get("/grabaciones/1/archivo").status_code == 302            # primero le exige cambiar la clave...
    nueva = "OtraClave-12345"
    assert suplantado.post("/perfil/contrasena", data={"password_actual": clave, "password_nueva": nueva, "password_repite": nueva}).status_code == 302
    r = suplantado.get("/grabaciones/1/archivo")                                  # ...y despues ve el video sin mas trabas
    assert r.status_code == 404 and r.data != WEBM                                # lo que DEBERIA pasar: que el administrador no llegue


# ============================================================================================================ (h) el historial
def _registro(fake_db, id_, sesion, paciente=1):
    fake_db.rows("Registros").append({"id": id_, "fk_id_paciente": paciente, "fk_id_ejercicio": 9, "repeticiones": 5, "duracion": 30,
                                      "finalizado_en": (_ahora() - timedelta(days=1)).isoformat(), "sesion_camara": sesion, "motivo_fin": "completo"})


def test_el_historial_y_ver_coinciden_en_el_borde_de_la_vigencia(actores, fake_db, almacen_fake, monkeypatch):
    """El enlace «Ver video» existe exactamente cuando ver no da 410: sin enlaces que lleven a un callejon ni videos ocultos que se puedan abrir."""
    import app.blueprints.grabaciones as modulo
    instante = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)
    _sembrar(fake_db, almacen_fake, creado=instante - timedelta(days=14), vence=instante)
    _registro(fake_db, 1, SESION)
    repo = Repositorio(fake_db)
    for ahora, hay_video in ((instante - timedelta(microseconds=1), True), (instante, False), (instante + timedelta(microseconds=1), False)):
        pagina = historial.pagina_de_historial(repo, 1, 1, ahora=ahora)
        assert (pagina.filas[0]["video"] is not None) is hay_video, ahora
        monkeypatch.setattr(modulo, "_ahora", lambda ahora=ahora: ahora)
        assert (actores["dueño"].get("/grabaciones/1").status_code == 200) is hay_video, ahora


def test_el_historial_no_entrega_la_ruta_ni_la_sesion_ni_el_paciente_que_grabo(actores, fake_db, video):
    _registro(fake_db, 1, SESION)
    html = texto(actores["dueño"].get("/paciente/1?pestana=historial"))
    assert "/grabaciones/1" in html and video["ruta"] not in html and "fk_id_usuario" not in html and "Ver video" in html
    props = datos_de_pagina(actores["dueño"].get("/paciente/1?pestana=historial"))
    assert all(set(f["video"]) == {"id", "elimina"} for f in _filas_del_historial(props) if f["video"])


def _filas_del_historial(datos):
    def buscar(x):
        if isinstance(x, dict):
            if "video" in x and "ejercicio" in x:
                yield x
            for v in x.values():
                yield from buscar(v)
        elif isinstance(x, list):
            for v in x:
                yield from buscar(v)
    return list(buscar(datos["props"]))


@pytest.mark.parametrize("quien", ("kine_ajeno", "administrador", "persona_mayor"))
def test_el_historial_de_otro_paciente_no_se_abre_ni_muestra_sus_videos(actores, fake_db, video, quien):
    _registro(fake_db, 1, SESION)
    r = actores[quien].get("/paciente/1?pestana=historial")
    assert r.status_code in (302, 403, 404) or quien == "administrador"           # el administrador ve la ficha, nunca el video (ver abajo); la persona mayor va al login
    assert "/grabaciones/1" not in texto(r) and "Ver video" not in texto(r)


def test_las_pantallas_de_la_persona_mayor_y_del_administrador_no_traen_enlaces_a_videos(actores, fake_db, video):
    _registro(fake_db, 1, SESION)
    for quien, rutas in (("persona_mayor", ("/mi", "/mi/sesion")), ("administrador", ("/usuarios", "/ejercicios", "/auditoria", "/paciente/1?pestana=historial"))):
        for ruta in rutas:
            r = actores[quien].get(ruta)
            assert r.status_code in (200, 302, 403, 404), (quien, ruta)
            assert "/grabaciones/1" not in texto(r) and "Ver video" not in texto(r), (quien, ruta)


# ========================================================================================================= (i) la casilla (solo el dueño, con CSRF)
@pytest.mark.parametrize("quien, estado", [("kine_ajeno", 403), ("administrador", 403), ("persona_mayor", 302), ("anonimo", 302)])
def test_nadie_que_no_sea_el_kinesiologo_del_paciente_mueve_la_casilla(actores, fake_db, quien, estado):
    antes = copy.deepcopy(_paciente(fake_db))
    for valor in ("y", ""):
        r = actores[quien].post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": valor})
        assert r.status_code == estado, (quien, r.status_code)
    assert _paciente(fake_db) == antes and not _eventos(fake_db, "pacientes.video_autorizado", "pacientes.video_retirado")


@pytest.mark.parametrize("quien", ("administrador", "persona_mayor"))
def test_ni_un_alta_nueva_puede_nacer_autorizada_por_quien_no_es_kinesiologo(actores, fake_db, quien):
    antes = len(fake_db.rows("Pacientes"))
    r = actores[quien].post("/pacientes/nuevo", data={**FORMULARIO, "nombrePaciente": "Alta ajena", "autorizaVideo": "y"})
    assert r.status_code == _estado_de(quien, 403) and len(fake_db.rows("Pacientes")) == antes


def test_un_paciente_nuevo_queda_a_nombre_de_quien_lo_crea_y_con_la_fecha_del_servidor(kine_b, fake_db):
    r = kine_b.post("/pacientes/nuevo", data={**FORMULARIO, "nombrePaciente": "Nueva Persona", "autorizaVideo": "y", "fk_id_kinesiologo": "2",
                                              "fkIdKinesiologo": "2", "autoriza_video_en": "2001-01-01T00:00:00+00:00", "autoriza_video": "0"})
    assert r.status_code == 302
    nuevo = fake_db.rows("Pacientes")[-1]
    assert nuevo["nombre_completo"] == "Nueva Persona" and nuevo["fk_id_kinesiologo"] == 3 and nuevo["autoriza_video"] is True
    assert abs(datetime.fromisoformat(nuevo["autoriza_video_en"]) - _ahora()) < timedelta(seconds=30)


def test_la_fecha_de_autorizacion_y_el_resto_de_columnas_no_se_escriben_desde_el_formulario(kine_a, fake_db):
    extras = {"autoriza_video_en": "2001-01-01T00:00:00+00:00", "autorizaVideoEn": "2001-01-01", "autoriza_video": "y", "fk_id_kinesiologo": "3",
              "activo": "false", "inactivado_en": "2001-01-01", "creado_por": "3", "id_paciente": "99"}
    r = kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": "y", **extras})
    assert r.status_code == 302
    p = _paciente(fake_db)
    assert p["autoriza_video"] is True and abs(datetime.fromisoformat(p["autoriza_video_en"]) - _ahora()) < timedelta(seconds=30)
    assert p["fk_id_kinesiologo"] == KINE_A and p["activo"] is True and p["id_paciente"] == 1 and "inactivado_en" not in p
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, **extras, "autorizaVideo": ""})
    assert _paciente(fake_db)["autoriza_video"] is False and _paciente(fake_db)["autoriza_video_en"] is None


def test_la_casilla_solo_cambia_por_un_post_nunca_por_un_get(kine_a, fake_db):
    for ruta in ("/paciente/1/editar?autorizaVideo=y&autoriza_video=true", "/paciente/1?autorizaVideo=y", "/paciente/1?pestana=datos&autorizaVideo=y",
                 "/pacientes?autorizaVideo=y"):
        assert kine_a.get(ruta).status_code == 200
    assert _paciente(fake_db).get("autoriza_video") in (False, None) and not _eventos(fake_db, "pacientes.video_autorizado")


def test_la_casilla_exige_csrf_y_el_token_de_otra_sesion_no_sirve(app_csrf, fake_db):
    mio, otro = app_csrf.test_client(), app_csrf.test_client()
    entrar(app_csrf, mio, "kinea")
    entrar(app_csrf, otro, "admin")
    antes = copy.deepcopy(fake_db.rows("Pacientes"))
    token_ajeno = token_de(otro, "/perfil")
    datos = {**FORMULARIO, "autorizaVideo": "y"}
    for intento in ({}, {"csrf_token": ""}, {"csrf_token": "falso"}, {"csrf_token": token_ajeno}):
        r = mio.post("/paciente/1/editar", data={**datos, **intento})
        assert r.status_code == 400 and "La página caducó" in texto(r), intento
    r = mio.post("/paciente/1/editar", data=datos, headers={"X-CSRFToken": "falso"})
    assert r.status_code == 400 and fake_db.rows("Pacientes") == antes and not _eventos(fake_db, "pacientes.video_autorizado")
    # con su propio token del formulario real, si:
    token = token_de(mio, "/paciente/1/editar")
    assert mio.post("/paciente/1/editar", data={**datos, "csrf_token": token}).status_code == 302
    assert _paciente(fake_db)["autoriza_video"] is True and len(_eventos(fake_db, "pacientes.video_autorizado")) == 1


def test_la_casilla_se_audita_una_vez_por_cambio_real_y_con_quien_y_sobre_quien(kine_a, fake_db):
    for valor in ("y", "y", "", "", "y"):
        assert kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": valor}).status_code == 302
    cambios = [(e["accion"], e["username"], e["rol"], e["paciente_id"]) for e in _eventos(fake_db, "pacientes.video_autorizado", "pacientes.video_retirado")]
    assert cambios == [("pacientes.video_autorizado", "kinea", "Kinesiologo", 1), ("pacientes.video_retirado", "kinea", "Kinesiologo", 1),
                       ("pacientes.video_autorizado", "kinea", "Kinesiologo", 1)]


def test_guardar_la_ficha_sin_la_casilla_la_retira_y_deja_rastro(kine_a, fake_db):
    """Decision del modulo 3 (ausente = no): un envio incompleto retira la autorizacion (falla hacia NO grabar) y queda en la auditoria."""
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": "y"})
    assert _paciente(fake_db)["autoriza_video"] is True
    kine_a.post("/paciente/1/editar", data=FORMULARIO)
    assert _paciente(fake_db)["autoriza_video"] is False and _paciente(fake_db)["autoriza_video_en"] is None
    assert [e["accion"] for e in _eventos(fake_db, "pacientes.video_autorizado", "pacientes.video_retirado")] == [
        "pacientes.video_autorizado", "pacientes.video_retirado"]


@pytest.mark.parametrize("valor", ["0", "off", "no", "False", "FALSE", "null", "undefined", "n"])
def test_un_valor_de_casilla_desmarcada_no_autoriza_el_video(kine_a, fake_db, valor):
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": valor})
    assert _paciente(fake_db).get("autoriza_video") in (False, None)


@pytest.mark.parametrize("valor", ["y", "on", "true", "1"])
def test_los_valores_que_manda_un_navegador_para_casilla_marcada_la_marcan(kine_a, fake_db, valor):
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": valor})
    assert _paciente(fake_db)["autoriza_video"] is True


@pytest.mark.parametrize("valor", ["Y", "ON", "On", "True", "TRUE"])
def test_la_casilla_marcada_no_distingue_mayusculas(kine_a, fake_db, valor):
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": valor})
    assert _paciente(fake_db)["autoriza_video"] is True


@pytest.mark.parametrize("valor", ["0", "off", "no", "", " y", "yes", "si", "2"])
def test_al_crear_un_paciente_un_valor_dudoso_de_la_casilla_tampoco_autoriza(kine_a, fake_db, valor):
    r = kine_a.post("/pacientes/nuevo", data={**FORMULARIO, "nombrePaciente": "Persona Dudosa", "autorizaVideo": valor})
    nueva = next(p for p in fake_db.rows("Pacientes") if p["nombre_completo"] == "Persona Dudosa")
    assert r.status_code == 302 and nueva["autoriza_video"] is False and nueva["autoriza_video_en"] is None


def test_la_casilla_con_valores_contradictorios_o_ausente_no_autoriza_y_no_se_repuebla_marcada():
    from werkzeug.datastructures import MultiDict

    from app.forms import valores
    from app.forms.pacientes import PacienteForm
    marcado = PacienteForm(MultiDict([("autorizaVideo", "y")]))
    assert marcado.autoriza_video() is True and valores(marcado)["autorizaVideo"] == "y"
    for datos in (MultiDict(), MultiDict([("autorizaVideo", "y"), ("autorizaVideo", "0")]), MultiDict([("autorizaVideo", "0")])):
        form = PacienteForm(datos)
        assert form.autoriza_video() is False and valores(form)["autorizaVideo"] == "", datos        # la pantalla no vuelve con la casilla marcada


def test_otras_acciones_sobre_el_paciente_no_tocan_la_autorizacion(kine_a, fake_db):
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": "y"})
    desde = _paciente(fake_db)["autoriza_video_en"]
    kine_a.post("/paciente/1/voz", data={"activa": "0"})
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "nombrePaciente": "Otro Nombre", "autorizaVideo": "y"})
    p = _paciente(fake_db)
    assert p["autoriza_video"] is True and p["autoriza_video_en"] == desde


@pytest.mark.xfail(strict=True, reason="LIMITE (Menor): si la auditoria no se puede escribir, el cambio de autorizacion ya quedo hecho y sin rastro (registrar_cambio nunca rompe la peticion)")
def test_un_cambio_de_autorizacion_no_queda_hecho_si_no_se_pudo_auditar(kine_a, fake_db, monkeypatch):
    from app.repositories import Repositorio

    original = Repositorio.registrar_auditoria

    def falla_en_los_cambios(self, evento):
        if str(evento.get("accion", "")).startswith("pacientes.video_"):
            raise RuntimeError("la auditoria no responde")
        return original(self, evento)

    monkeypatch.setattr(Repositorio, "registrar_auditoria", falla_en_los_cambios)
    kine_a.post("/paciente/1/editar", data={**FORMULARIO, "autorizaVideo": "y"})
    assert not _eventos(fake_db, "pacientes.video_autorizado")                     # no hay rastro...
    assert not _paciente(fake_db).get("autoriza_video")                            # ...asi que no deberia haber cambio


# ========================================================================================================= menores diferidos del modulo 3
@pytest.mark.xfail(strict=True, reason="LIMITE (Menor): cada peticion Range baja el archivo COMPLETO del almacen (hasta 30 MB) y recorta en memoria")
def test_un_range_no_baja_todo_el_archivo_del_almacen(actores, video, almacen_fake, monkeypatch):
    bajados = []
    original = almacen_fake.bajar
    monkeypatch.setattr(almacen_fake, "bajar", lambda ruta: bajados.append(len(original(ruta))) or original(ruta))
    assert actores["dueño"].get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"}).status_code == 206
    assert bajados and max(bajados) <= 10


def test_cada_peticion_baja_a_lo_mas_una_vez_el_archivo_y_nada_si_no_corresponde(actores, video, almacen_fake, monkeypatch):
    """El costo de ese limite esta acotado: UNA descarga por peticion del dueño y ninguna para quien no puede verlo ni para lo vencido."""
    llamadas = []
    original = almacen_fake.bajar
    monkeypatch.setattr(almacen_fake, "bajar", lambda ruta: llamadas.append(ruta) or original(ruta))
    for quien in NO_DUEÑOS + ("anonimo",):
        actores[quien].get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"})
        actores[quien].get("/grabaciones/1/descargar")
    assert llamadas == []
    actores["dueño"].get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"})
    actores["dueño"].get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"})
    assert len(llamadas) == 2
    actores["dueño"].get("/grabaciones/1")                                  # la pagina no baja el video
    assert len(llamadas) == 2
    assert actores["dueño"].head("/grabaciones/1/archivo").data == b"" and len(llamadas) == 3       # un HEAD sin cuerpo tambien baja el archivo entero


@pytest.mark.parametrize("ruta", ("/grabaciones/1/archivo", "/grabaciones/1/descargar"))
def test_una_fila_sin_archivo_no_se_hace_pasar_por_un_almacen_caido(actores, video, almacen_fake, ruta):
    almacen_fake.archivos.clear()                                               # el almacen responde, pero el archivo ya no esta
    r = actores["dueño"].get(ruta)
    assert r.status_code in (404, 410)
    assert "no responde" not in r.get_data(as_text=True) and "ya no está disponible" in r.get_data(as_text=True)      # y lo dice con claridad


@pytest.mark.parametrize("ruta", ("/grabaciones/1/archivo", "/grabaciones/1/descargar"))
def test_un_almacen_que_falla_de_verdad_sigue_dando_503(actores, video, almacen_fake, ruta):
    almacen_fake.fallar.add("bajar")
    r = actores["dueño"].get(ruta)
    assert r.status_code == 503 and "no responde" in r.get_data(as_text=True)


@pytest.mark.parametrize("ruta", ("/grabaciones/1/archivo", "/grabaciones/1/descargar"))
def test_la_fila_sin_archivo_de_otro_kinesiologo_sigue_siendo_404_y_no_dice_que_el_archivo_falta(actores, video, almacen_fake, ruta):
    almacen_fake.archivos.clear()
    for quien in NO_DUEÑOS:
        assert actores[quien].get(ruta).status_code == _estado_de(quien, 404), quien


@pytest.mark.parametrize("ruta", ("/grabaciones/1/archivo", "/grabaciones/1/descargar"))
def test_un_almacen_caido_no_filtra_nada_y_no_sirve_a_nadie_mas(actores, video, almacen_fake, ruta):
    almacen_fake.fallar.add("bajar")
    r = actores["dueño"].get(ruta)
    assert r.status_code == 503 and video["ruta"] not in texto(r) and "RuntimeError" not in texto(r) and WEBM not in r.data
    for quien in NO_DUEÑOS:
        assert actores[quien].get(ruta).status_code == _estado_de(quien, 404)            # el 503 tampoco confirma la existencia a un ajeno


def test_la_aplicacion_deja_pasar_al_administrador_por_el_paciente_asi_que_solo_el_rol_lo_frena(actores, video):
    """``puede_acceder_paciente`` dice que si al administrador (ve las fichas): la UNICA barrera de la aplicacion contra el es el chequeo de
    rol de ``_solo_kinesiologo``. Con la base real lo frena ademas la politica de fila (ver la prueba de integracion)."""
    from app import auth
    with actores["administrador"] as c:
        c.get("/perfil")
        assert auth.puede_acceder_paciente(1) is True
    assert actores["administrador"].get("/grabaciones/1/archivo").status_code == 404


# ==================================================================================== (g) guarda de la migracion (politica de fila)
MIGRACIONES = Path(__file__).resolve().parent.parent / "supabase" / "migrations"
PROHIBIDO_EN_LA_POLITICA = ("puede_gestionar_paciente", "puede_ver_paciente", "es_admin", "'Administrador'", "'Paciente'", "paciente_id", "true")


def _sin_comentarios(sql):
    return re.sub(r"/\*.*?\*/", " ", re.sub(r"--[^\n]*", " ", sql), flags=re.S)


def _sentencias(sql):
    """Las sentencias del SQL sin comentarios (corta por «;» fuera de los bloques de dolares)."""
    sql = _sin_comentarios(sql)
    partes, actual, en_bloque = [], [], False
    for trozo in re.split(r"(\$\$)", sql):
        if trozo == "$$":
            en_bloque = not en_bloque
        if not en_bloque and trozo != "$$":
            segmentos = trozo.split(";")
            for s in segmentos[:-1]:
                actual.append(s)
                partes.append("".join(actual))
                actual = []
            actual.append(segmentos[-1])
        else:
            actual.append(trozo)
    partes.append("".join(actual))
    return [" ".join(p.split()) for p in partes if p.strip()]


def politica_vigente(archivos, nombre="kmr_grabaciones_leer"):
    """La ULTIMA definicion de la politica entre todas las migraciones (en orden), sin comentarios; None si no existe o la borra al final."""
    ultima = None
    for archivo in archivos:
        for s in _sentencias(archivo.read_text() if isinstance(archivo, Path) else archivo):
            if re.match(rf"create policy {nombre}\b", s, re.I):
                ultima = s
            elif re.match(rf"drop policy (if exists )?{nombre}\b", s, re.I):
                ultima = None
    return ultima


def problemas_de_la_politica(sentencia):
    """Lo que hace que la politica deje ver videos a quien no es el kinesiologo del paciente (lista vacia = bien)."""
    if sentencia is None:
        return ["la politica no existe"]
    usando = re.search(r"\busing\s*\((.*)\)\s*$", sentencia, re.I)
    if not usando:
        return ["sin using"]
    cuerpo = usando.group(1).lower()
    problemas = [f"usa {p}" for p in PROHIBIDO_EN_LA_POLITICA if p.lower() in cuerpo]
    if "es_kine_del_paciente(fk_id_paciente)" not in cuerpo.replace(" ", ""):
        problemas.append("no usa es_kine_del_paciente(fk_id_paciente)")
    if not re.search(r"for select\b", sentencia, re.I):
        problemas.append("no es solo de select")
    if not re.search(r"\bto authenticated\b", sentencia, re.I):
        problemas.append("no es solo para authenticated")
    return problemas


def _migraciones():
    return sorted(MIGRACIONES.glob("*.sql"))


def test_la_politica_de_lectura_de_grabaciones_no_incluye_al_administrador_ni_a_la_persona_mayor():
    politica = politica_vigente(_migraciones())
    assert politica and "puede_gestionar_paciente" not in politica, politica
    assert problemas_de_la_politica(politica) == [], politica


@pytest.mark.parametrize("mutacion", [
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (kinemira.puede_gestionar_paciente(fk_id_paciente));",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (kinemira.es_kine_del_paciente(fk_id_paciente) or kinemira.es_admin());",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (kinemira.puede_ver_paciente(fk_id_paciente));",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (kinemira.es_kine_del_paciente(fk_id_paciente) or kinemira.rol() = 'Paciente');",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (true);",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for all to authenticated using (kinemira.es_kine_del_paciente(fk_id_paciente));",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to anon, authenticated using (kinemira.es_kine_del_paciente(fk_id_paciente));",
    "create policy kmr_grabaciones_leer on \"Grabaciones\" for select to authenticated using (kinemira.es_kinesiologo());",
])
def test_la_guarda_muerde_cuando_la_politica_se_abre(mutacion):
    """Mutacion: si alguien reescribe la politica de alguna de estas formas, la guarda debe verlo (si no, la prueba de arriba no protege nada)."""
    original = (MIGRACIONES / "20261128100000_grabaciones.sql").read_text()
    assert problemas_de_la_politica(politica_vigente([original])) == []
    assert problemas_de_la_politica(politica_vigente([original, mutacion])) != [], mutacion


def test_el_comentario_de_la_migracion_que_menciona_la_funcion_no_dispara_la_guarda():
    """El encabezado de la migracion cita ``puede_gestionar_paciente`` (para explicar por que NO se usa): leer el archivo entero daria un falso positivo."""
    texto_sql = (MIGRACIONES / "20261128100000_grabaciones.sql").read_text()
    assert "puede_gestionar_paciente" in texto_sql and "puede_gestionar_paciente" not in " ".join(_sentencias(texto_sql))


def test_una_migracion_posterior_que_borre_la_politica_o_la_redefina_se_ve():
    original = (MIGRACIONES / "20261128100000_grabaciones.sql").read_text()
    assert politica_vigente([original, 'drop policy if exists kmr_grabaciones_leer on "Grabaciones";']) is None
    assert problemas_de_la_politica(None) != []
    redefinida = 'drop policy if exists kmr_grabaciones_leer on "Grabaciones"; create policy kmr_grabaciones_leer on "Grabaciones" for select to authenticated using (kinemira.es_admin());'
    assert problemas_de_la_politica(politica_vigente([original, redefinida])) != []


def test_ninguna_migracion_abre_la_escritura_ni_la_lectura_de_grabaciones_a_los_usuarios():
    todas = [s for m in _migraciones() for s in _sentencias(m.read_text())]
    concesiones = [s for s in todas if re.search(r'on\s+(table\s+)?(public\.)?"?Grabaciones"?\s+(to|from)\b', s, re.I) and s.lower().startswith(("grant", "revoke"))]
    for s in concesiones:
        if s.lower().startswith("grant"):
            assert re.fullmatch(r"grant select on \"Grabaciones\" to authenticated|grant all on \"Grabaciones\" to service_role", s, re.I), s
    politicas = [s for s in todas if re.search(r'create policy \w+ on "?Grabaciones"?', s, re.I)]
    assert len(politicas) == 1 and "for select" in politicas[0].lower()
    assert not [s for s in todas if re.search(r'grant\s+(all|insert|update|delete|truncate)[^;]*"?Grabaciones"?[^;]*\b(authenticated|anon|public)\b', s, re.I)]
    assert not [s for s in todas if re.search(r"alter table \"?Grabaciones\"? (disable|no force) row level security", s, re.I)]
    assert any(re.search(r'alter table "Grabaciones" enable row level security', s, re.I) for s in todas)


def test_la_funcion_que_decide_exige_ser_kinesiologo_y_el_dueño_y_no_nombra_al_administrador():
    definicion = next(s for m in _migraciones() for s in _sentencias(m.read_text()) if re.match(r"create or replace function kinemira\.es_kine_del_paciente", s, re.I))
    cuerpo = definicion.lower()
    assert "kinemira.es_kinesiologo()" in cuerpo and "p.fk_id_kinesiologo = kinemira.usuario_id()" in cuerpo and "p.id_paciente = p_id" in cuerpo
    assert "es_admin" not in cuerpo and "puede_" not in cuerpo and "security definer" in cuerpo and "search_path = ''" in cuerpo
    assert not re.search(r"\bor\b", re.sub(r"p\.id_paciente = p_id and ", "", cuerpo.split("select", 1)[1]).split("from public")[0]), "un OR abriria el acceso"


def test_el_bucket_es_privado_y_nadie_recibe_politicas_de_storage_en_las_migraciones():
    todas = [s for m in _migraciones() for s in _sentencias(m.read_text())]
    assert not [s for s in todas if re.search(r"create policy .* on storage\.objects", s, re.I)]
    bucket = " ".join(s for s in todas if "storage.buckets" in s and "grabaciones" in s)
    assert "false" in bucket and "'video/webm'" in bucket and "'video/mp4'" in bucket and "public = false" in bucket
