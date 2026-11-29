"""Video de los ejercicios (M1): ticket firmado, vencimiento a los 14 dias, guardado idempotente y ruta del archivo.

Nada de esto toca la base real: el repositorio va sobre el doble en memoria y el almacen es ``FakeAlmacen`` (tests/conftest.py).
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.repositories import Repositorio
from app.services import almacen_video, evaluacion, grabaciones
from app.settings import Settings, get_settings
from tests.conftest import KINE_A

SECRETO = "secreto-de-prueba-0123456789abcdef0123"
SESION = "6f1c2a9e-3b7d-4c55-9a10-7d2e8b1f0c44"
OTRA_SESION = "0b9d4f6a-1e2c-4a3b-8c7d-5e6f7a8b9c0d"
AHORA = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc)
VIDEO = b"\x1a\x45\xdf\xa3" + b"v" * 200          # cabecera de WebM + relleno: el almacen no mira el contenido


def _autorizar(fake_db, id_paciente=1, valor=True):
    next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)["autoriza_video"] = valor


def _ticket(**cambios):
    datos = {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": SESION, **cambios}
    return grabaciones.verificar_ticket(SECRETO, grabaciones.emitir_ticket(SECRETO, **datos), datos["usuario"])


@pytest.fixture
def repo(fake_db):
    _autorizar(fake_db)
    return Repositorio(fake_db)


# ---------------------------------------------------------------------------------------------------- vencimiento

def test_vence_a_los_catorce_dias():
    assert grabaciones.vence_en(AHORA, 14) == AHORA + timedelta(days=14)
    assert grabaciones.vence_en(AHORA) == AHORA + timedelta(days=14)              # sin dias: GRABACIONES_DIAS (14)
    chile = timezone(timedelta(hours=-3))
    assert grabaciones.vence_en(AHORA.astimezone(chile), 14) == datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def test_esta_vigente_solo_si_vence_despues_de_ahora_en_el_borde_exacto():
    """Misma regla que ``listar_grabaciones_de`` (``eliminar_en > ahora``) y la purga (``eliminar_en <= ahora``): en el instante en
    que vence, el video ya no existe."""
    vence = AHORA + timedelta(days=14)
    fila = {"eliminar_en": vence.isoformat()}
    micro = timedelta(microseconds=1)
    assert grabaciones.esta_vigente(fila, vence - micro) is True
    assert grabaciones.esta_vigente(fila, vence) is False                 # el borde: vence justo ahora
    assert grabaciones.esta_vigente(fila, vence + micro) is False
    assert grabaciones.esta_vigente({"eliminar_en": vence.isoformat().replace("+00:00", "Z")}, vence - micro) is True
    assert grabaciones.esta_vigente({"eliminar_en": vence.astimezone(timezone(timedelta(hours=-3))).isoformat()}, vence) is False
    assert grabaciones.esta_vigente({"eliminar_en": vence.replace(tzinfo=None).isoformat()}, vence - micro) is True     # sin zona = UTC


@pytest.mark.parametrize("fila", [None, {}, {"eliminar_en": None}, {"eliminar_en": ""}, {"eliminar_en": "mañana"}, {"eliminar_en": 12}])
def test_esta_vigente_no_adivina_si_la_fecha_no_se_entiende(fila):
    assert grabaciones.esta_vigente(fila, AHORA) is False                 # ante la duda, no se sirve


def test_esta_vigente_coincide_con_lo_que_lista_y_con_lo_que_purga(repo):
    vence = AHORA + timedelta(days=14)
    fila, _ = repo.guardar_grabacion({"fk_id_paciente": 1, "fk_id_usuario": KINE_A, "fk_id_ejercicio": 9, "sesion_camara": SESION,
                                      "ruta": "1/x.webm", "mime": "video/webm", "bytes": 5, "duracion": 1,
                                      "creado_en": AHORA.isoformat(), "eliminar_en": vence.isoformat()})
    for ahora in (vence - timedelta(seconds=1), vence, vence + timedelta(seconds=1)):
        listada = bool(repo.listar_grabaciones_de(1, ahora))
        purgable = bool(repo.listar_grabaciones_vencidas(ahora, 10))
        assert grabaciones.esta_vigente(fila, ahora) is listada is (not purgable), ahora


def test_el_dia_en_que_se_elimina_va_en_hora_de_chile():
    # 2026-12-12 01:30 UTC es el 11/12 a las 22:30 en Chile (verano, UTC-3): para la persona el video se va el 11.
    assert grabaciones.dia_de_eliminacion({"eliminar_en": "2026-12-12T01:30:00+00:00"}) == "11/12"
    assert grabaciones.dia_de_eliminacion({"eliminar_en": "2026-12-12T15:00:00+00:00"}) == "12/12"
    assert grabaciones.dia_de_eliminacion({}) == ""


def test_el_nombre_de_la_descarga_sale_solo_de_numeros_y_no_de_texto_de_nadie():
    fila = {"fk_id_paciente": 7, "fk_id_ejercicio": 9, "creado_en": "2026-11-28T15:00:00+00:00", "mime": "video/webm",
            "ruta": "../../etc/passwd", "sesion_camara": "<script>"}
    assert grabaciones.nombre_de_descarga(fila) == "video-paciente-7-ejercicio-9-2026-11-28.webm"
    assert grabaciones.nombre_de_descarga({**fila, "mime": "video/mp4; codecs=avc1"}) == "video-paciente-7-ejercicio-9-2026-11-28.mp4"
    # un creado_en de madrugada UTC cae el dia anterior en Chile: el nombre dice la fecha en que la persona hizo el ejercicio
    assert grabaciones.nombre_de_descarga({**fila, "creado_en": "2026-11-28T01:00:00+00:00"}).endswith("2026-11-27.webm")


def test_lo_que_se_guarda_vence_a_los_catorce_dias_de_creado(repo, almacen_fake):
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 41.6, AHORA)
    assert motivo is None
    assert datetime.fromisoformat(fila["creado_en"]) == AHORA
    assert datetime.fromisoformat(fila["eliminar_en"]) == AHORA + timedelta(days=14)


def test_los_ajustes_traen_los_valores_pedidos_por_el_cliente():
    ajustes = Settings(_env_file=None, flask_secret_key="x" * 32, supabase_url="http://x", supabase_service_role_key="k",
                       supabase_anon_key="a", supabase_jwt_secret="j" * 32)
    assert (ajustes.grabaciones_activas, ajustes.grabaciones_dias, ajustes.grabaciones_max_mb) == (True, 14, 30)


# ---------------------------------------------------------------------------------------------------- ticket

def test_el_ticket_ata_usuario_paciente_ejercicio_y_sesion():
    datos = _ticket()
    assert (datos["usuario"], datos["paciente"], datos["ejercicio"], datos["sesion_camara"]) == (KINE_A, 1, 9, SESION)


def test_un_ticket_de_otro_usuario_no_sirve():
    ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A + 1) is None
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is not None


def test_un_ticket_vencido_no_sirve():
    ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    assert grabaciones.VIGENCIA_SEGUNDOS == 6 * 3600
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A, max_age=-1) is None


@pytest.mark.parametrize("ticket", [None, "", 42, "esto-no-es-un-ticket", "a.b.c"])
def test_un_ticket_que_no_es_un_ticket_no_sirve(ticket):
    assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is None


def test_un_ticket_falsificado_o_firmado_con_otro_secreto_no_sirve():
    ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=SESION)
    assert grabaciones.verificar_ticket("otro-secreto-0123456789abcdef0123456", ticket, KINE_A) is None
    cuerpo, _, firma = ticket.partition(".")
    assert grabaciones.verificar_ticket(SECRETO, "A" + cuerpo + "." + firma, KINE_A) is None     # cuerpo alterado, firma vieja


def test_el_token_de_evaluacion_no_se_acepta_como_ticket_de_video():
    token = evaluacion.emitir(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, tipo="sentadilla", sesion=SESION)
    assert grabaciones.verificar_ticket(SECRETO, token, KINE_A) is None


def test_un_ticket_con_una_sesion_que_no_es_un_identificador_no_sirve():
    for sesion in ("../../otro", "a/b", "x" * 200, "con espacio", ""):
        ticket = grabaciones.emitir_ticket(SECRETO, usuario=KINE_A, paciente=1, ejercicio=9, sesion_camara=sesion)
        assert grabaciones.verificar_ticket(SECRETO, ticket, KINE_A) is None, sesion


# ---------------------------------------------------------------------------------------------------- guardar

def test_guardar_deja_el_archivo_y_la_fila_a_nombre_del_paciente_del_ticket(repo, almacen_fake):
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 41.6, AHORA)
    assert motivo is None
    assert (fila["fk_id_paciente"], fila["fk_id_usuario"], fila["fk_id_ejercicio"]) == (1, KINE_A, 9)
    assert (fila["sesion_camara"], fila["mime"], fila["bytes"], float(fila["duracion"])) == (SESION, "video/webm", len(VIDEO), 41.6)
    assert fila["ruta"] == f"1/{SESION}.webm"
    assert almacen_fake.archivos[fila["ruta"]] == (VIDEO, "video/webm")
    assert repo.get_grabacion(fila["id"])["ruta"] == fila["ruta"]
    assert repo.get_grabacion_de_sesion(SESION)["id"] == fila["id"]


def test_guardar_es_idempotente_por_sesion_camara(repo, almacen_fake, fake_db):
    primera, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA)
    assert motivo is None
    otro_contenido = b"otro" * 50
    segunda, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), otro_contenido, "video/webm", 99, AHORA + timedelta(minutes=1))
    assert motivo == "ya_subida" and segunda["id"] == primera["id"]
    assert len(fake_db.rows("Grabaciones")) == 1
    assert almacen_fake.archivos[primera["ruta"]][0] == VIDEO               # el segundo envio no pisa el archivo ya guardado
    assert len(almacen_fake.archivos) == 1


def test_el_repositorio_tampoco_duplica_la_sesion(repo):
    fila = {"fk_id_paciente": 1, "fk_id_usuario": KINE_A, "fk_id_ejercicio": 9, "sesion_camara": SESION, "ruta": f"1/{SESION}.webm",
            "mime": "video/webm", "bytes": 10, "duracion": 1, "creado_en": AHORA.isoformat(),
            "eliminar_en": (AHORA + timedelta(days=14)).isoformat()}
    primera, creada = repo.guardar_grabacion(fila)
    segunda, creada_otra_vez = repo.guardar_grabacion({**fila, "bytes": 99})
    assert (creada, creada_otra_vez) == (True, False) and segunda["id"] == primera["id"] and segunda["bytes"] == 10


def test_si_dos_subidas_llegan_a_la_vez_gana_la_primera(repo, fake_db, monkeypatch):
    fila = {"fk_id_paciente": 1, "fk_id_usuario": KINE_A, "fk_id_ejercicio": 9, "sesion_camara": SESION, "ruta": f"1/{SESION}.webm",
            "mime": "video/webm", "bytes": 10, "duracion": 1, "creado_en": AHORA.isoformat(),
            "eliminar_en": (AHORA + timedelta(days=14)).isoformat()}
    primera, _ = repo.guardar_grabacion(fila)
    real, llamadas = Repositorio.get_grabacion_de_sesion, []

    def ciego_la_primera_vez(self, sesion):                     # la comprobacion previa no la ve: el indice unico de la base decide
        llamadas.append(sesion)
        return None if len(llamadas) == 1 else real(self, sesion)
    monkeypatch.setattr(Repositorio, "get_grabacion_de_sesion", ciego_la_primera_vez)
    segunda, creada = repo.guardar_grabacion({**fila, "bytes": 99})
    assert creada is False and segunda["id"] == primera["id"] and len(fake_db.rows("Grabaciones")) == 1


@pytest.mark.parametrize("mime", ["text/html", "image/png", "application/octet-stream", "video/x-matroska", "audio/webm", "", None])
def test_rechaza_mime_que_no_es_video(repo, almacen_fake, fake_db, mime):
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, mime, 10, AHORA)
    assert (fila, motivo) == (None, "formato")
    assert almacen_fake.archivos == {} and fake_db.rows("Grabaciones") == []
    assert grabaciones.mime_permitido(mime) is False


def test_acepta_webm_y_mp4_aunque_el_navegador_agregue_los_codecs(repo, almacen_fake):
    for mime in ("video/webm", "video/mp4", "video/webm;codecs=vp9", "Video/WebM; codecs=vp8,opus", "video/mp4;codecs=avc1.42E01E"):
        assert grabaciones.mime_permitido(mime) is True, mime
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm;codecs=vp9", 10, AHORA)
    assert motivo is None and fila["mime"] == "video/webm" and fila["ruta"].endswith(".webm")      # se guarda el tipo, sin parametros
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(sesion_camara=OTRA_SESION), VIDEO, "video/mp4", 10, AHORA)
    assert motivo is None and fila["ruta"] == f"1/{OTRA_SESION}.mp4" and almacen_fake.archivos[fila["ruta"]][1] == "video/mp4"


def test_rechaza_mas_del_tope_de_bytes(repo, almacen_fake, fake_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "grabaciones_max_mb", 1)               # el tope sale de GRABACIONES_MAX_MB
    justo = b"v" * (1024 * 1024)
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), justo + b"v", "video/webm", 10, AHORA)
    assert (fila, motivo) == (None, "demasiado_grande")
    assert almacen_fake.archivos == {} and fake_db.rows("Grabaciones") == []
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), justo, "video/webm", 10, AHORA)
    assert motivo is None and fila["bytes"] == 1024 * 1024                      # el tope mismo si cabe


def test_rechaza_un_archivo_vacio(repo, almacen_fake, fake_db):
    assert grabaciones.guardar(repo, almacen_fake, _ticket(), b"", "video/webm", 10, AHORA) == (None, "vacio")
    assert almacen_fake.archivos == {} and fake_db.rows("Grabaciones") == []


def test_sin_autorizacion_del_paciente_no_se_guarda_nada(repo, almacen_fake, fake_db):
    _autorizar(fake_db, 1, False)                       # la retiraron despues de emitir el ticket
    assert grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA) == (None, "sin_autorizacion")
    assert almacen_fake.archivos == {} and fake_db.rows("Grabaciones") == []


def test_un_paciente_que_no_existe_no_recibe_video(repo, almacen_fake, fake_db):
    assert grabaciones.guardar(repo, almacen_fake, _ticket(paciente=999), VIDEO, "video/webm", 10, AHORA) == (None, "sin_autorizacion")
    assert almacen_fake.archivos == {}


def test_con_las_grabaciones_apagadas_no_se_guarda_nada(repo, almacen_fake, fake_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "grabaciones_activas", False)
    assert grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA) == (None, "desactivado")
    assert almacen_fake.archivos == {} and fake_db.rows("Grabaciones") == []


def test_sin_ticket_valido_no_se_guarda_nada(repo, almacen_fake):
    assert grabaciones.guardar(repo, almacen_fake, None, VIDEO, "video/webm", 10, AHORA) == (None, "ticket")
    assert grabaciones.guardar(repo, almacen_fake, {"paciente": 1}, VIDEO, "video/webm", 10, AHORA) == (None, "ticket")
    assert almacen_fake.archivos == {}


def test_la_duracion_que_no_es_creible_se_guarda_vacia(repo, almacen_fake):
    for sesion, duracion in ((SESION, "mucho"), (OTRA_SESION, -5), ("aaaaaaaa-1e2c-4a3b-8c7d-5e6f7a8b9c0d", float("nan")),
                             ("bbbbbbbb-1e2c-4a3b-8c7d-5e6f7a8b9c0d", 10 ** 9)):
        fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(sesion_camara=sesion), VIDEO, "video/webm", duracion, AHORA)
        assert motivo is None and fila["duracion"] is None, duracion


def test_si_falla_el_almacen_al_subir_no_queda_una_fila_sin_archivo(repo, almacen_fake, fake_db):
    almacen_fake.fallar.add("subir")
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA)
    assert (fila, motivo) == (None, "almacen")
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_si_falla_la_fila_se_borra_el_archivo_recien_subido(repo, almacen_fake, fake_db, monkeypatch):
    def explota(self, fila):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "guardar_grabacion", explota)
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA)
    assert (fila, motivo) == (None, "base")
    assert almacen_fake.archivos == {}                          # ni un archivo sin fila


# ---------------------------------------------------------------------------------------------------- ruta del archivo

def test_la_ruta_no_se_puede_forzar_desde_el_nombre():
    assert almacen_video.ruta_de(7, SESION, "video/webm") == f"7/{SESION}.webm"
    assert almacen_video.AlmacenVideo.ruta_de(7, SESION, "video/mp4") == f"7/{SESION}.mp4"
    for sesion in ("../../otro/x", "..", "a/b", "a\\b", "a b", "x.webm/../..", "", "x" * 100, "ñandú-0001-0001"):
        with pytest.raises(ValueError):
            almacen_video.ruta_de(7, sesion, "video/webm")
    for paciente in ("7/../8", "../8", "7;8", None, "", -1, 0, True, 7.5):
        with pytest.raises(ValueError):
            almacen_video.ruta_de(paciente, SESION, "video/webm")
    for mime in ("text/html", "video/webm/../x", "", None):
        with pytest.raises(ValueError):
            almacen_video.ruta_de(7, SESION, mime)


def test_guardar_arma_la_ruta_con_el_paciente_del_ticket_y_nunca_con_otros_datos(repo, almacen_fake, fake_db):
    _autorizar(fake_db, 2)
    fila, _ = grabaciones.guardar(repo, almacen_fake, _ticket(paciente=2), VIDEO, "video/webm", 10, AHORA)
    assert fila["ruta"].startswith("2/") and fila["fk_id_paciente"] == 2
    ticket_forzado = {"usuario": KINE_A, "paciente": 1, "ejercicio": 9, "sesion_camara": "../../2/robada"}
    assert grabaciones.guardar(repo, almacen_fake, ticket_forzado, VIDEO, "video/webm", 10, AHORA) == (None, "ticket")
    assert list(almacen_fake.archivos) == [fila["ruta"]]


def test_una_sesion_ya_guardada_para_otro_paciente_no_se_reasigna(repo, almacen_fake, fake_db):
    _autorizar(fake_db, 2)
    original, _ = grabaciones.guardar(repo, almacen_fake, _ticket(paciente=2), VIDEO, "video/webm", 10, AHORA)
    fila, motivo = grabaciones.guardar(repo, almacen_fake, _ticket(paciente=1), VIDEO, "video/webm", 10, AHORA)
    assert (fila, motivo) == (None, "ticket")
    assert fake_db.rows("Grabaciones")[0]["fk_id_paciente"] == original["fk_id_paciente"] == 2


# ---------------------------------------------------------------------------------------------------- almacen de verdad

def test_el_almacen_sube_baja_y_borra_en_el_bucket_privado(fake_db):
    almacen = almacen_video.AlmacenVideo(fake_db)
    ruta = almacen_video.ruta_de(1, SESION, "video/webm")
    almacen.subir(ruta, VIDEO, "video/webm")
    assert fake_db.storage.archivos("grabaciones")[ruta]["tipo"] == "video/webm"
    assert almacen.bajar(ruta) == VIDEO
    with pytest.raises(almacen_video.YaExiste):                  # la misma ruta otra vez: no se pisa (dos envios a la vez no se sobrescriben)
        almacen.subir(ruta, b"nuevo", "video/webm")
    assert almacen.bajar(ruta) == VIDEO
    almacen.borrar(ruta)
    assert fake_db.storage.archivos("grabaciones") == {}
    almacen.borrar(ruta)                                         # borrar lo que ya no esta no es un error
    with pytest.raises(almacen_video.ArchivoAusente):            # el almacen responde, el archivo no esta: no es una caida
        almacen.bajar(ruta)


def test_el_almacen_reconoce_el_duplicado_que_contesta_storage_y_deja_pasar_los_demas_errores():
    from storage3.exceptions import StorageApiError

    class Cliente:
        def __init__(self, error):
            self.storage, self.error = self, error

        def from_(self, _bucket):
            return self

        def upload(self, *_args):
            raise self.error
    duplicado = StorageApiError("The resource already exists", "Duplicate", "409")             # lo que contesta Storage de verdad
    with pytest.raises(almacen_video.YaExiste):
        almacen_video.AlmacenVideo(Cliente(duplicado)).subir("1/x.webm", b"x", "video/webm")
    for otro in (StorageApiError("Bucket not found", "Bucket not found", "404"), StorageApiError("boom", "InternalError", "500"), TimeoutError("lento")):
        with pytest.raises(type(otro)):
            almacen_video.AlmacenVideo(Cliente(otro)).subir("1/x.webm", b"x", "video/webm")


def test_el_almacen_distingue_un_archivo_ausente_de_una_falla_con_los_errores_reales_de_storage():
    from storage3.exceptions import StorageApiError

    class Cliente:
        def __init__(self, error):
            self.storage, self.error = self, error

        def from_(self, _bucket):
            return self

        def download(self, _ruta):
            raise self.error
    ausente = StorageApiError("Object not found", "not_found", "404")                   # lo que contesta Storage cuando falta el archivo
    with pytest.raises(almacen_video.ArchivoAusente):
        almacen_video.AlmacenVideo(Cliente(ausente)).bajar("1/x.webm")
    for falla in (StorageApiError("Bucket not found", "Bucket not found", "404"), StorageApiError("boom", "InternalError", "500"),
                  StorageApiError("Unauthorized", "Unauthorized", "401"), TimeoutError("lento")):
        with pytest.raises(type(falla)) as visto:
            almacen_video.AlmacenVideo(Cliente(falla)).bajar("1/x.webm")
        assert not isinstance(visto.value, almacen_video.ArchivoAusente), falla


def test_el_almacen_usa_el_bucket_que_se_le_pida(fake_db):
    almacen_video.AlmacenVideo(fake_db, bucket="otro").subir("1/x.webm", b"x", "video/webm")
    assert list(fake_db.storage.archivos("otro")) == ["1/x.webm"] and fake_db.storage.archivos("grabaciones") == {}


# ---------------------------------------------------------------------------------------------------- repositorio

def test_el_repositorio_lista_las_grabaciones_vigentes_de_un_paciente_de_la_mas_nueva_a_la_mas_vieja(repo, almacen_fake):
    for n, sesion in enumerate((SESION, OTRA_SESION)):
        grabaciones.guardar(repo, almacen_fake, _ticket(sesion_camara=sesion), VIDEO, "video/webm", 10, AHORA + timedelta(hours=n))
    assert [g["sesion_camara"] for g in repo.listar_grabaciones_de(1, AHORA + timedelta(days=1))] == [OTRA_SESION, SESION]
    assert repo.listar_grabaciones_de(2, AHORA + timedelta(days=1)) == []


def test_eliminar_grabacion_borra_la_fila(repo, almacen_fake):
    fila, _ = grabaciones.guardar(repo, almacen_fake, _ticket(), VIDEO, "video/webm", 10, AHORA)
    repo.eliminar_grabacion(fila["id"])
    assert repo.get_grabacion(fila["id"]) is None and repo.get_grabacion_de_sesion(SESION) is None
    repo.eliminar_grabacion(fila["id"])                          # idempotente
