"""Video de los ejercicios (M3): el kinesiologo ve, descarga y autoriza.

Nada de esto toca la base real: el repositorio va sobre el doble en memoria y el almacen es ``FakeAlmacen`` (tests/conftest.py).
El doble NO emula la politica de filas de ``Grabaciones``: aqui se prueba lo que decide la aplicacion (el rol, el paciente propio,
el vencimiento); lo que decide la base se verifico con Postgres real en el modulo 1.
"""

import io
from datetime import datetime, timedelta, timezone

import pytest

from app.repositories import Repositorio
from app.services import almacen_video, grabaciones
from app.utils import formato
from tests.conftest import KINE_A, PACIENTE_USUARIO, datos_de_pagina, texto

SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
SESION_2 = "0b9d4f6a-1e2c-4a3b-8c7d-5e6f7a8b9c0d"
SESION_3 = "7a1e5c30-9d44-4b0c-8e2f-1c3d5e7f9a02"
WEBM = b"\x1a\x45\xdf\xa3" + bytes(range(256)) * 4                      # 1028 bytes, cada posicion distinguible
MP4 = b"\x00\x00\x00\x18ftypisom" + bytes(range(256)) * 2
RUTAS = ("/grabaciones/{id}", "/grabaciones/{id}/archivo", "/grabaciones/{id}/descargar")
LABEL_CASILLA = "Autoriza que se grabe video de sus ejercicios (se borra a los 14 días)"


def _ahora():
    return datetime.now(timezone.utc)


def _sembrar(fake_db, almacen, *, id=1, paciente=1, ejercicio=9, sesion=SESION, creado=None, vence=None, datos=WEBM, mime="video/webm",
             con_archivo=True):
    """Una grabacion ya guardada: la fila y su archivo (como los dejaria ``guardar``). Por defecto: hecha hace 4 dias, vence en 10."""
    creado = creado or _ahora() - timedelta(days=4)
    vence = vence or creado + timedelta(days=14)
    ruta = almacen_video.ruta_de(paciente, sesion, mime)
    if con_archivo:
        almacen.archivos[ruta] = (datos, mime)
    fila = {"id": id, "fk_id_paciente": paciente, "fk_id_usuario": PACIENTE_USUARIO, "fk_id_ejercicio": ejercicio, "sesion_camara": sesion,
            "ruta": ruta, "mime": mime, "bytes": len(datos), "duracion": 75.0, "creado_en": creado.isoformat(), "eliminar_en": vence.isoformat()}
    fake_db.rows("Grabaciones").append(fila)
    return fila


def _casilla(html):
    """La etiqueta ``<input>`` de la casilla de autorizacion tal como llego al navegador."""
    coincidencias = [t for t in __import__("re").findall(r"<input[^>]*>", html) if 'name="autorizaVideo"' in t]
    assert len(coincidencias) == 1, coincidencias
    return coincidencias[0]


def _eventos(fake_db, accion=None):
    return [e for e in fake_db.rows("Auditoria") if accion is None or e["accion"] == accion]


@pytest.fixture
def video(fake_db, almacen_fake):
    return _sembrar(fake_db, almacen_fake)


# ============================================================================================ quien puede entrar
def test_el_kine_del_paciente_ve_y_descarga(kine_a, video):
    pagina = kine_a.get("/grabaciones/1")
    assert pagina.status_code == 200
    t = texto(pagina)
    assert "Sentadilla" in t and "María González" in t                                       # ejercicio y paciente
    assert 'src="/grabaciones/1/archivo"' in t and "/grabaciones/1/descargar" in t           # el reproductor y la descarga
    assert "se elimina el " + grabaciones.dia_de_eliminacion(video) in t                       # «se elimina el dd/mm»

    archivo = kine_a.get("/grabaciones/1/archivo")
    assert archivo.status_code == 200 and archivo.data == WEBM and archivo.mimetype == "video/webm"
    descarga = kine_a.get("/grabaciones/1/descargar")
    assert descarga.status_code == 200 and descarga.data == WEBM


@pytest.mark.parametrize("ruta", RUTAS)
def test_otro_kine_recibe_404(kine_b, video, ruta):
    r = kine_b.get(ruta.format(id=1))
    assert r.status_code == 404 and WEBM not in r.data                                       # ni el paciente 1 es suyo ni «no es tuyo»: no existe


@pytest.mark.parametrize("ruta", RUTAS)
def test_el_administrador_y_el_paciente_no_acceden(admin, login_as, video, ruta):
    assert admin.get(ruta.format(id=1)).status_code == 404                                   # el administrador no ve videos (ni sabe si existen)
    persona = login_as("paciente")
    assert persona.get(ruta.format(id=1)).status_code == 302                                 # tampoco la propia persona mayor (sin sesion en la zona del personal: al login)


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_sesion_redirige_al_login(client, video, ruta):
    r = client.get(ruta.format(id=1))
    assert r.status_code == 302 and "/login" in r.headers["Location"] and WEBM not in r.data


def test_una_grabacion_que_no_existe_o_con_un_id_absurdo_es_404(kine_a, video):
    for id_ in (2, 999, 0, 10 ** 30):
        for ruta in RUTAS:
            assert kine_a.get(ruta.format(id=id_)).status_code == 404, (ruta, id_)


def test_un_paciente_dado_de_baja_deja_de_dar_acceso_a_sus_videos(kine_a, fake_db, video):
    kine_a.post("/paciente/1/eliminar")
    assert fake_db.rows("Grabaciones") and kine_a.get("/grabaciones/1/archivo").status_code == 404


def test_las_rutas_de_ver_solo_se_entregan_a_la_pantalla_del_kinesiologo(kine_a, admin, video):
    assert "grabaciones.ver" in datos_de_pagina(kine_a.get("/pacientes"))["global"]["rutas"]
    assert "grabaciones.ver" not in datos_de_pagina(admin.get("/usuarios"))["global"]["rutas"]


# ================================================================================================== lo vencido
@pytest.mark.parametrize("ruta", RUTAS)
def test_una_grabacion_vencida_da_410_aunque_no_se_purgo(kine_a, fake_db, almacen_fake, ruta):
    _sembrar(fake_db, almacen_fake, creado=_ahora() - timedelta(days=15), vence=_ahora() - timedelta(minutes=1))
    r = kine_a.get(ruta.format(id=1))
    assert r.status_code == 410 and WEBM not in r.data
    assert "ya no está disponible" in texto(r)                                                # mensaje claro, no una pagina en blanco
    assert len(fake_db.rows("Grabaciones")) == 1 and almacen_fake.archivos             # ver no purga: el archivo sigue ahi, pero no se sirve


def test_justo_en_el_instante_en_que_vence_ya_no_se_sirve(kine_a, fake_db, almacen_fake, monkeypatch):
    instante = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)
    _sembrar(fake_db, almacen_fake, creado=instante - timedelta(days=14), vence=instante)
    reloj = {"ahora": instante - timedelta(seconds=1)}

    import app.blueprints.grabaciones as modulo
    monkeypatch.setattr(modulo, "_ahora", lambda: reloj["ahora"])
    assert kine_a.get("/grabaciones/1/archivo").status_code == 200
    reloj["ahora"] = instante
    assert kine_a.get("/grabaciones/1/archivo").status_code == 410


def test_una_fila_con_la_fecha_rota_no_se_sirve(kine_a, fake_db, video):
    video["eliminar_en"] = None
    assert kine_a.get("/grabaciones/1/archivo").status_code == 410


# ================================================================================================ el archivo
def test_el_archivo_acepta_range(kine_a, video):
    total = len(WEBM)
    completo = kine_a.get("/grabaciones/1/archivo")
    assert completo.status_code == 200 and completo.headers["Accept-Ranges"] == "bytes" and int(completo.headers["Content-Length"]) == total

    primeros = kine_a.get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"})
    assert primeros.status_code == 206 and primeros.data == WEBM[:10]
    assert primeros.headers["Content-Range"] == f"bytes 0-9/{total}" and primeros.mimetype == "video/webm"

    resto = kine_a.get("/grabaciones/1/archivo", headers={"Range": "bytes=1000-"})            # lo que pide el reproductor al saltar
    assert resto.status_code == 206 and resto.data == WEBM[1000:] and resto.headers["Content-Range"] == f"bytes 1000-{total - 1}/{total}"

    cola = kine_a.get("/grabaciones/1/archivo", headers={"Range": "bytes=-5"})
    assert cola.status_code == 206 and cola.data == WEBM[-5:]

    fuera = kine_a.get("/grabaciones/1/archivo", headers={"Range": f"bytes={total + 10}-"})
    assert fuera.status_code == 416 and WEBM not in fuera.data


def test_un_range_no_salta_ninguna_comprobacion(kine_b, admin, video):
    for cliente in (kine_b, admin):
        assert cliente.get("/grabaciones/1/archivo", headers={"Range": "bytes=0-9"}).status_code == 404


def test_el_tipo_sale_de_la_fila_y_nunca_de_la_peticion(kine_a, fake_db, almacen_fake):
    _sembrar(fake_db, almacen_fake, id=3, sesion=SESION_3, datos=MP4, mime="video/mp4")
    for ruta in ("/grabaciones/3/archivo", "/grabaciones/3/descargar"):
        r = kine_a.get(ruta + "?mime=text/html&tipo=text/html&content_type=text/html", headers={"Accept": "text/html", "Content-Type": "text/html"})
        assert r.status_code == 200 and r.headers["Content-Type"] == "video/mp4", ruta
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Cache-Control"] == "private, no-store"                           # un video de salud no se queda en ningun cache


def test_la_fila_con_un_tipo_que_no_es_video_no_se_sirve(kine_a, fake_db, video):
    video["mime"] = "text/html"                                                            # la base lo impide con un check; aqui se prueba el cinturon
    for ruta in ("/grabaciones/1/archivo", "/grabaciones/1/descargar"):
        r = kine_a.get(ruta)
        assert r.status_code == 404 and WEBM not in r.data


def test_si_el_almacen_no_responde_se_dice_y_no_se_filtra_nada(kine_a, video, almacen_fake):
    almacen_fake.fallar.add("bajar")
    for ruta in ("/grabaciones/1/archivo", "/grabaciones/1/descargar"):
        r = kine_a.get(ruta)
        assert r.status_code == 503 and "RuntimeError" not in texto(r) and video["ruta"] not in texto(r)
    assert kine_a.get("/grabaciones/1").status_code == 200                                  # la pagina no necesita el archivo para mostrarse


def test_la_descarga_es_attachment(kine_a, fake_db, video):
    # Nada de lo que escribio una persona entra en el nombre: ni el del paciente ni el del ejercicio ni la ruta.
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)["nombre_completo"] = 'María "<b>X</b>"/../'
    next(e for e in fake_db.rows("Ejercicios") if e["id"] == 9)["nombre"] = 'Sentadilla\r\nSet-Cookie: a=b'
    r = kine_a.get("/grabaciones/1/descargar")
    cabecera = r.headers["Content-Disposition"]
    fecha = formato.a_datetime_local(video["creado_en"]).strftime("%Y-%m-%d")
    assert cabecera.startswith("attachment;") and f"video-paciente-1-ejercicio-9-{fecha}.webm" in cabecera
    assert not any(x in cabecera for x in ("María", "Sentadilla", "Set-Cookie", "..", "<", '"<'))
    assert r.mimetype == "video/webm" and r.headers["X-Content-Type-Options"] == "nosniff" and "Set-Cookie" not in r.headers


def test_el_archivo_para_el_reproductor_va_en_linea_y_no_como_descarga(kine_a, video):
    assert not kine_a.get("/grabaciones/1/archivo").headers.get("Content-Disposition", "").startswith("attachment")


# =================================================================================================== la pagina
def test_la_pagina_del_video_es_accesible_y_no_arranca_sola(kine_a, video):
    t = texto(kine_a.get("/grabaciones/1"))
    assert "<video" in t and " controls" in t and "autoplay" not in t and 'preload="metadata"' in t
    assert "aria-label=" in t and "<style" not in t
    assert "Descargar el video" in t and "Volver al historial" in t
    assert "/paciente/1?pestana=historial" in t                                              # de vuelta a donde estaba
    assert "sin sonido" in t                                                                   # se avisa: no tiene audio


def test_la_pagina_dice_cuando_se_hizo_y_cuanto_dura(kine_a, video):
    t = texto(kine_a.get("/grabaciones/1"))
    assert "1:15" in t                                                                          # 75 s, con el mismo formato del historial
    assert formato.fecha_hora(video["creado_en"]).split(",")[0] in t


# ================================================================================================== auditoria
def test_ver_y_descargar_quedan_en_la_auditoria(kine_a, fake_db, video):
    for ruta in RUTAS:
        assert kine_a.get(ruta.format(id=1)).status_code == 200
    for accion, ruta in (("grabaciones.ver", "/grabaciones/1"), ("grabaciones.archivo", "/grabaciones/1/archivo"),
                         ("grabaciones.descargar", "/grabaciones/1/descargar")):
        (e,) = _eventos(fake_db, accion)
        assert (e["username"], e["usuario_id"], e["rol"], e["paciente_id"], e["resultado"], e["metodo"], e["ruta"]) == \
               ("kinea", KINE_A, "Kinesiologo", 1, "ok", "GET", ruta)


def test_las_etiquetas_de_la_auditoria_se_leen_en_castellano():
    from app.auditoria import etiqueta
    for accion in ("grabaciones.ver", "grabaciones.archivo", "grabaciones.descargar", "grabaciones.subir",
                   "pacientes.video_autorizado", "pacientes.video_retirado"):
        assert etiqueta(accion) != accion, accion


def test_un_intento_ajeno_tambien_queda_en_la_auditoria(kine_b, admin, fake_db, video):
    kine_b.get("/grabaciones/1/descargar")
    admin.get("/grabaciones/1")
    e1, e2 = _eventos(fake_db, "grabaciones.descargar")[0], _eventos(fake_db, "grabaciones.ver")[0]
    assert (e1["username"], e1["estado_http"], e1["resultado"]) == ("kineb", 404, "fallido")
    assert (e2["username"], e2["estado_http"], e2["resultado"]) == ("admin", 404, "fallido")


def test_una_grabacion_vencida_tambien_queda_en_la_auditoria_con_su_paciente(kine_a, fake_db, almacen_fake):
    _sembrar(fake_db, almacen_fake, vence=_ahora() - timedelta(minutes=1))
    kine_a.get("/grabaciones/1/archivo")
    (e,) = _eventos(fake_db, "grabaciones.archivo")
    assert (e["estado_http"], e["paciente_id"]) == (410, 1)


def test_la_subida_tambien_queda_en_la_auditoria_con_su_paciente(kine_a, fake_db, almacen_fake):
    from app import app as flask_app
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == 1)["autoriza_video"] = True
    ticket = grabaciones.emitir_ticket(flask_app.secret_key, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    r = kine_a.post("/grabaciones/subir", data={"ticket": ticket, "duracion": "5", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    (e,) = _eventos(fake_db, "grabaciones.subir")
    assert (e["username"], e["paciente_id"], e["resultado"], e["metodo"]) == ("kinea", 1, "ok", "POST")


def test_la_subida_con_un_ticket_malo_no_inventa_un_paciente(kine_a, fake_db):
    r = kine_a.post("/grabaciones/subir", data={"ticket": "falso", "video": (io.BytesIO(WEBM), "g.webm", "video/webm")},
                    content_type="multipart/form-data")
    assert r.status_code == 401
    (e,) = _eventos(fake_db, "grabaciones.subir")
    assert e["paciente_id"] is None and e["resultado"] == "denegado"


# ================================================================================================= el historial
def _registro(fake_db, id_, sesion, fecha, paciente=1):
    fake_db.rows("Registros").append({"id": id_, "fk_id_paciente": paciente, "fk_id_rutina": 1, "fk_id_ejercicio": 9, "finalizado_en": fecha,
                                      "repeticiones": 6, "duracion": 45, "motivo_fin": "finalizada", "repeticiones_incompletas": 0,
                                      "movimientos_bruscos": 0, "alertas_asimetria": 0, "sesion_camara": sesion})


def test_el_historial_muestra_el_enlace_solo_si_hay_video_vigente(kine_a, fake_db, almacen_fake):
    ahora = _ahora()
    _registro(fake_db, 1, SESION, (ahora - timedelta(days=1)).isoformat())                    # con video vigente
    _registro(fake_db, 2, SESION_2, (ahora - timedelta(days=20)).isoformat())                 # su video ya vencio (y aun no se purgo)
    _registro(fake_db, 3, SESION_3, (ahora - timedelta(days=2)).isoformat())                  # nunca tuvo video
    vigente = _sembrar(fake_db, almacen_fake, id=1, sesion=SESION, creado=ahora - timedelta(days=1))
    _sembrar(fake_db, almacen_fake, id=2, sesion=SESION_2, creado=ahora - timedelta(days=20), vence=ahora - timedelta(days=6))
    t = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert t.count("Ver video") == 1 and 'href="/grabaciones/1"' in t and "/grabaciones/2" not in t
    assert "se elimina el " + grabaciones.dia_de_eliminacion(vigente) in t
    assert t.count("se elimina el") == 1                                                       # el que no tiene video, o lo tiene vencido, no dice nada


def test_el_historial_sin_ningun_video_no_agrega_columna_ni_texto(kine_a, fake_db):
    _registro(fake_db, 1, SESION, (_ahora() - timedelta(days=1)).isoformat())
    t = texto(kine_a.get("/paciente/1?pestana=historial"))
    assert "Ver video" not in t and "se elimina" not in t and ">Video<" not in t


def test_el_historial_no_junta_un_video_vencido_aunque_el_repositorio_lo_devuelva():
    """Cinturon y tirantes: ``listar_grabaciones_de_sesiones`` ya filtra, pero si algun dia devolviera una vencida no se muestra."""
    from app.services import historial
    ahora = _ahora()

    class Repo:
        def listar_grabaciones_de_sesiones(self, *_):
            return [{"id": 1, "sesion_camara": SESION, "eliminar_en": (ahora - timedelta(minutes=1)).isoformat()},
                    {"id": 2, "sesion_camara": SESION_2, "eliminar_en": (ahora + timedelta(days=1)).isoformat()}]
    videos = historial.videos_de(Repo(), 1, [{"sesion_camara": SESION}, {"sesion_camara": SESION_2}, {"sesion_camara": None}], ahora)
    assert list(videos) == [SESION_2]


def test_el_historial_no_junta_videos_de_otro_paciente(kine_a, fake_db, almacen_fake):
    _registro(fake_db, 1, SESION, (_ahora() - timedelta(days=1)).isoformat())
    _sembrar(fake_db, almacen_fake, id=5, paciente=3, sesion=SESION)                           # misma sesion pero de otro paciente (no pasa; se prueba el cierre)
    assert "Ver video" not in texto(kine_a.get("/paciente/1?pestana=historial"))


def test_el_historial_sigue_funcionando_si_no_se_pueden_leer_los_videos(kine_a, fake_db, monkeypatch):
    from app.repositories import Repositorio

    def roto(self, *a, **k):
        raise RuntimeError("tabla Grabaciones sin migrar")
    monkeypatch.setattr(Repositorio, "listar_grabaciones_de_sesiones", roto)
    _registro(fake_db, 1, SESION, (_ahora() - timedelta(days=1)).isoformat())
    r = kine_a.get("/paciente/1?pestana=historial")
    assert r.status_code == 200 and "Sentadilla" in texto(r) and "Ver video" not in texto(r)


def test_listar_el_historial_purga_lo_vencido_si_toca(kine_a, fake_db, almacen_fake):
    vieja = _sembrar(fake_db, almacen_fake, id=1, creado=_ahora() - timedelta(days=20), vence=_ahora() - timedelta(days=6))
    assert kine_a.get("/paciente/1?pestana=historial").status_code == 200
    assert fake_db.rows("Grabaciones") == [] and vieja["ruta"] in almacen_fake.borrados      # ya liberado, sin esperar al cron


def test_el_historial_de_una_pagina_pide_los_videos_en_una_sola_consulta(kine_a, fake_db, almacen_fake, monkeypatch):
    for i in range(1, 11):
        _registro(fake_db, i, f"aaaaaaaa-0000-4000-8000-{i:012d}", (_ahora() - timedelta(hours=i)).isoformat())
    grabaciones.purgar_si_toca(Repositorio(fake_db), almacen_fake, _ahora())                  # la purga de la hora ya corrio: no suma consultas
    consultas = []
    original = fake_db.table
    monkeypatch.setattr(fake_db, "table", lambda nombre: (consultas.append(nombre), original(nombre))[1])
    assert kine_a.get("/paciente/1?pestana=historial").status_code == 200
    assert consultas.count("Grabaciones") == 1                                                  # no una por fila


# ==================================================================================== la casilla de autorizacion
FICHA = {"nombrePaciente": "María González", "fechaNacimiento": "1948-03-14", "genero": "femenino", "fkIdLimitacion": "7",
         "peso": "62,5", "estatura": "1,55"}


def _paciente(fake_db, id_=1):
    return next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_)


def test_la_casilla_de_autorizacion_se_guarda_y_se_audita(kine_a, fake_db):
    assert not _paciente(fake_db).get("autoriza_video")
    antes = _ahora()
    r = kine_a.post("/paciente/1/editar", data={**FICHA, "autorizaVideo": "y"})
    assert r.status_code == 302
    p = _paciente(fake_db)
    assert p["autoriza_video"] is True
    assert antes - timedelta(seconds=1) <= datetime.fromisoformat(p["autoriza_video_en"]) <= _ahora() + timedelta(seconds=1)
    (e,) = _eventos(fake_db, "pacientes.video_autorizado")
    assert (e["username"], e["usuario_id"], e["paciente_id"], e["resultado"], e["rol"]) == ("kinea", KINE_A, 1, "ok", "Kinesiologo")

    r = kine_a.post("/paciente/1/editar", data=FICHA)                                         # la desmarca
    assert r.status_code == 302
    p = _paciente(fake_db)
    assert p["autoriza_video"] is False and p["autoriza_video_en"] is None                    # sin autorizacion no queda «desde cuando»
    (e,) = _eventos(fake_db, "pacientes.video_retirado")
    assert (e["username"], e["paciente_id"], e["resultado"]) == ("kinea", 1, "ok")
    assert len(_eventos(fake_db, "pacientes.video_autorizado")) == 1                           # cada cambio, una vez


def test_guardar_otra_vez_con_la_casilla_marcada_conserva_desde_cuando_autoriza(kine_a, fake_db):
    kine_a.post("/paciente/1/editar", data={**FICHA, "autorizaVideo": "y"})
    primera = _paciente(fake_db)["autoriza_video_en"]
    kine_a.post("/paciente/1/editar", data={**FICHA, "nombrePaciente": "María G.", "autorizaVideo": "y"})
    assert _paciente(fake_db)["autoriza_video_en"] == primera
    assert len(_eventos(fake_db, "pacientes.video_autorizado")) == 1                           # no hubo cambio: no se audita como cambio
    kine_a.post("/paciente/1/editar", data={**FICHA, "nombrePaciente": "María G."})
    kine_a.post("/paciente/1/editar", data={**FICHA, "nombrePaciente": "María G."})           # ya estaba apagada: tampoco es un cambio
    assert len(_eventos(fake_db, "pacientes.video_retirado")) == 1


def test_apagar_la_casilla_no_borra_los_videos_ya_grabados(kine_a, fake_db, almacen_fake, video):
    _paciente(fake_db)["autoriza_video"] = True
    kine_a.post("/paciente/1/editar", data=FICHA)
    assert _paciente(fake_db)["autoriza_video"] is False
    assert len(fake_db.rows("Grabaciones")) == 1 and video["ruta"] in almacen_fake.archivos and almacen_fake.borrados == []
    assert kine_a.get("/grabaciones/1/archivo").status_code == 200                              # y se siguen viendo hasta que vencen


def test_el_formulario_ofrece_la_casilla_y_avisa_que_apagarla_no_borra(kine_a, fake_db):
    for ruta in ("/paciente/1/editar", "/pacientes/nuevo"):
        t = texto(kine_a.get(ruta))
        assert LABEL_CASILLA in t and 'name="autorizaVideo"' in t and 'type="checkbox"' in t, ruta
        assert "no borra los videos ya grabados" in t and "solo tú" in t, ruta
        assert "checked" not in _casilla(t), ruta                                                # por defecto, apagada
    _paciente(fake_db)["autoriza_video"] = True
    assert "checked" in _casilla(texto(kine_a.get("/paciente/1/editar")))


def test_la_casilla_vuelve_marcada_si_el_formulario_tenia_otro_error(kine_a, fake_db):
    r = kine_a.post("/paciente/1/editar", data={**FICHA, "nombrePaciente": "", "autorizaVideo": "y"})
    assert r.status_code == 400
    assert "checked" in _casilla(texto(r))
    assert not _paciente(fake_db).get("autoriza_video") and _eventos(fake_db, "pacientes.video_autorizado") == []


def test_la_casilla_al_crear_el_paciente(kine_a, fake_db):
    r = kine_a.post("/pacientes/nuevo", data={**FICHA, "nombrePaciente": "Nueva Persona", "autorizaVideo": "y"})
    assert r.status_code == 302
    nuevo = next(p for p in fake_db.rows("Pacientes") if p["nombre_completo"] == "Nueva Persona")
    assert nuevo["autoriza_video"] is True and nuevo["autoriza_video_en"]
    (e,) = _eventos(fake_db, "pacientes.video_autorizado")
    assert e["paciente_id"] == nuevo["id_paciente"]
    sin = kine_a.post("/pacientes/nuevo", data={**FICHA, "nombrePaciente": "Otra Persona"})
    otra = next(p for p in fake_db.rows("Pacientes") if p["nombre_completo"] == "Otra Persona")
    assert sin.status_code == 302 and otra["autoriza_video"] is False and otra["autoriza_video_en"] is None
    assert len(_eventos(fake_db, "pacientes.video_autorizado")) == 1


def test_otro_kine_no_puede_cambiar_la_autorizacion_de_un_paciente_ajeno(kine_b, fake_db):
    assert kine_b.post("/paciente/1/editar", data={**FICHA, "autorizaVideo": "y"}).status_code == 403
    assert not _paciente(fake_db).get("autoriza_video") and _eventos(fake_db, "pacientes.video_autorizado") == []


def test_la_fecha_de_autorizacion_no_se_puede_escribir_desde_el_formulario(kine_a, fake_db):
    kine_a.post("/paciente/1/editar", data={**FICHA, "autorizaVideo": "y", "autoriza_video_en": "1999-01-01T00:00:00+00:00",
                                            "autoriza_video": "1"})
    assert datetime.fromisoformat(_paciente(fake_db)["autoriza_video_en"]).year >= 2026


def test_la_ficha_dice_si_el_video_esta_autorizado(kine_a, fake_db):
    assert "No autorizado" in texto(kine_a.get("/paciente/1"))
    kine_a.post("/paciente/1/editar", data={**FICHA, "autorizaVideo": "y"})
    t = texto(kine_a.get("/paciente/1"))
    assert "Video de sus ejercicios" in t and "Autorizado" in t and "No autorizado" not in t


def test_un_formulario_que_no_trae_la_casilla_no_cambia_nada_si_ya_estaba_apagada(kine_a, fake_db):
    kine_a.post("/paciente/2/editar", data={**FICHA, "nombrePaciente": "José P."})
    assert _eventos(fake_db, "pacientes.video_retirado") == [] and not _paciente(fake_db, 2).get("autoriza_video_en")
