"""Video de los ejercicios (M1): la purga borra el archivo y la fila de lo vencido, y solo de lo vencido.

Lo vencido no se sirve aunque la purga no haya corrido (``listar_grabaciones_de`` lo oculta); la purga solo libera el espacio.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.repositories import Repositorio
from app.services import grabaciones

AHORA = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc)
VIDEO = b"\x1a\x45\xdf\xa3" + b"v" * 64


def _sesion(n):
    return f"{n:08d}-1e2c-4a3b-8c7d-5e6f7a8b9c0d"


@pytest.fixture
def repo(fake_db):
    return Repositorio(fake_db)


def _guardada(repo, almacen, n, eliminar_en, paciente=1):
    """Una grabacion ya subida (archivo y fila) que vence en ``eliminar_en``."""
    ruta = f"{paciente}/{_sesion(n)}.webm"
    almacen.subir(ruta, VIDEO, "video/webm")
    fila, _ = repo.guardar_grabacion({
        "fk_id_paciente": paciente, "fk_id_usuario": 2, "fk_id_ejercicio": 9, "sesion_camara": _sesion(n), "ruta": ruta,
        "mime": "video/webm", "bytes": len(VIDEO), "duracion": 12, "creado_en": (eliminar_en - timedelta(days=14)).isoformat(),
        "eliminar_en": eliminar_en.isoformat()})
    return fila


def test_purgar_borra_archivo_y_fila_de_las_vencidas(repo, almacen_fake, fake_db):
    a = _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=1))
    b = _guardada(repo, almacen_fake, 2, AHORA - timedelta(seconds=1))
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (2, 0)
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}                     # ni filas ni archivos huerfanos
    assert repo.get_grabacion(a["id"]) is None and repo.get_grabacion(b["id"]) is None


def test_purgar_no_toca_las_vigentes(repo, almacen_fake, fake_db):
    vencida = _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=1))
    vigente = _guardada(repo, almacen_fake, 2, AHORA + timedelta(days=3))
    justo = _guardada(repo, almacen_fake, 3, AHORA + timedelta(seconds=1))
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (1, 0)
    assert [f["id"] for f in fake_db.rows("Grabaciones")] == [vigente["id"], justo["id"]]
    assert set(almacen_fake.archivos) == {vigente["ruta"], justo["ruta"]} and vencida["ruta"] not in almacen_fake.archivos


def test_si_falla_el_archivo_la_fila_queda_para_reintentar(repo, almacen_fake, fake_db):
    mala = _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=2))
    buena = _guardada(repo, almacen_fake, 2, AHORA - timedelta(days=1))
    almacen_fake.fallar_borrado = {mala["ruta"]}                                          # el almacen falla solo con ese archivo
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (1, 1)
    assert [f["id"] for f in fake_db.rows("Grabaciones")] == [mala["id"]]                 # la fila sigue: no hay un archivo sin fila
    assert set(almacen_fake.archivos) == {mala["ruta"]} and buena["ruta"] not in almacen_fake.archivos
    almacen_fake.fallar_borrado = set()                                                   # al volver el almacen, el reintento termina
    assert grabaciones.purgar(repo, almacen_fake, AHORA + timedelta(hours=1)) == (1, 0)
    assert fake_db.rows("Grabaciones") == [] and almacen_fake.archivos == {}


def test_si_falla_borrar_la_fila_el_reintento_la_termina(repo, almacen_fake, fake_db, monkeypatch):
    fila = _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=1))
    original = Repositorio.eliminar_grabacion

    def explota(self, id_grabacion):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "eliminar_grabacion", explota)
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (0, 1)
    assert almacen_fake.archivos == {} and len(fake_db.rows("Grabaciones")) == 1          # ya sin archivo, pero la fila sigue vencida
    monkeypatch.setattr(Repositorio, "eliminar_grabacion", original)
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (1, 0)                        # borrar un archivo que ya no esta no es un error
    assert fake_db.rows("Grabaciones") == [] and repo.get_grabacion(fila["id"]) is None


def test_purgar_es_idempotente(repo, almacen_fake, fake_db):
    _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=1))
    vigente = _guardada(repo, almacen_fake, 2, AHORA + timedelta(days=1))
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (1, 0)
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (0, 0)
    assert grabaciones.purgar(repo, almacen_fake, AHORA) == (0, 0)
    assert [f["id"] for f in fake_db.rows("Grabaciones")] == [vigente["id"]] and list(almacen_fake.archivos) == [vigente["ruta"]]


def test_purgar_respeta_el_limite_y_empieza_por_las_mas_viejas(repo, almacen_fake, fake_db):
    for n in (1, 2, 3):
        _guardada(repo, almacen_fake, n, AHORA - timedelta(days=n))                       # la 3 es la mas vieja
    assert grabaciones.purgar(repo, almacen_fake, AHORA, limite=2) == (2, 0)
    assert [f["sesion_camara"] for f in fake_db.rows("Grabaciones")] == [_sesion(1)]
    assert grabaciones.purgar(repo, almacen_fake, AHORA, limite=2) == (1, 0)


def test_listar_no_devuelve_vencidas_aunque_no_se_hayan_purgado(repo, almacen_fake, fake_db):
    vencida = _guardada(repo, almacen_fake, 1, AHORA - timedelta(minutes=1))
    justo = _guardada(repo, almacen_fake, 2, AHORA)                                       # vence en este mismo instante: ya no se sirve
    vigente = _guardada(repo, almacen_fake, 3, AHORA + timedelta(minutes=1))
    assert [g["id"] for g in repo.listar_grabaciones_de(1, AHORA)] == [vigente["id"]]
    assert len(fake_db.rows("Grabaciones")) == 3 and vencida["ruta"] in almacen_fake.archivos and justo["ruta"] in almacen_fake.archivos
    assert [g["id"] for g in repo.listar_grabaciones_vencidas(AHORA, 10)] == [vencida["id"], justo["id"]]


def test_simular_solo_cuenta(app, repo, almacen_fake, fake_db):
    ahora = datetime.now(timezone.utc)
    _guardada(repo, almacen_fake, 1, ahora - timedelta(days=2))
    _guardada(repo, almacen_fake, 2, ahora - timedelta(hours=1))
    _guardada(repo, almacen_fake, 3, ahora + timedelta(days=5))
    assert grabaciones.purgar(repo, almacen_fake, ahora, simular=True) == (2, 0)
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones", "--simular"])
    assert r.exit_code == 0 and "Vencidas: 2" in r.output, r.output
    assert len(fake_db.rows("Grabaciones")) == 3 and len(almacen_fake.archivos) == 3      # no se borro nada
    assert almacen_fake.borrados == []


def test_el_comando_purga_todo_lo_vencido_y_lo_informa(app, repo, almacen_fake, fake_db):
    ahora = datetime.now(timezone.utc)
    for n in range(1, 6):
        _guardada(repo, almacen_fake, n, ahora - timedelta(days=n))
    vigente = _guardada(repo, almacen_fake, 9, ahora + timedelta(days=5))
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 0 and "Borradas: 5" in r.output and "Fallidas: 0" in r.output, r.output
    assert [f["id"] for f in fake_db.rows("Grabaciones")] == [vigente["id"]] and list(almacen_fake.archivos) == [vigente["ruta"]]


def test_el_comando_avisa_de_las_fallidas_y_no_se_queda_dando_vueltas(app, repo, almacen_fake, fake_db):
    ahora = datetime.now(timezone.utc)
    mala = _guardada(repo, almacen_fake, 1, ahora - timedelta(days=1))
    almacen_fake.fallar.add("borrar")
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 1 and "Borradas: 0" in r.output and "Fallidas: 1" in r.output, r.output      # distinto de 0: el cron se entera
    assert [f["id"] for f in fake_db.rows("Grabaciones")] == [mala["id"]]


def test_el_comando_sale_con_cero_si_no_hubo_fallidas(app, repo, almacen_fake, fake_db):
    ahora = datetime.now(timezone.utc)
    _guardada(repo, almacen_fake, 1, ahora - timedelta(days=1))
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 0 and "Borradas: 1" in r.output and "Fallidas: 0" in r.output, r.output
    assert fake_db.rows("Grabaciones") == []
    assert app.test_cli_runner().invoke(args=["purgar-grabaciones"]).exit_code == 0          # y sin nada que purgar tambien


def test_si_todo_falla_el_comando_se_detiene_y_sale_distinto_de_cero(app, repo, almacen_fake, fake_db):
    """El almacen caido: no pide filas sin fin (la lista de excluidas viaja en la URL); se detiene tras 400 fallidas."""
    ahora = datetime.now(timezone.utc)
    for n in range(1, 651):
        _guardada(repo, almacen_fake, n, ahora - timedelta(days=1, minutes=2000 - n))
    almacen_fake.fallar.add("borrar")
    r = app.test_cli_runner().invoke(args=["purgar-grabaciones"])
    assert r.exit_code == 1 and "Borradas: 0" in r.output and "Fallidas: 400" in r.output, r.output
    assert len(fake_db.rows("Grabaciones")) == 650


def test_purgar_si_toca_corre_a_lo_mas_una_vez_por_hora(repo, almacen_fake, fake_db):
    grabaciones.reiniciar_purga()
    _guardada(repo, almacen_fake, 1, AHORA - timedelta(days=1))
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA) == (1, 0)
    _guardada(repo, almacen_fake, 2, AHORA - timedelta(days=1))
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA + timedelta(minutes=59)) is None   # aun no toca
    assert len(fake_db.rows("Grabaciones")) == 1
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA + timedelta(minutes=61)) == (1, 0)
    assert fake_db.rows("Grabaciones") == []


def test_reiniciar_la_purga_permite_volver_a_correrla(repo, almacen_fake):
    grabaciones.reiniciar_purga()
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA) == (0, 0)
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA) is None
    grabaciones.reiniciar_purga()
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA) == (0, 0)


def test_purgar_si_toca_nunca_rompe_a_quien_lo_llama(repo, almacen_fake, monkeypatch):
    grabaciones.reiniciar_purga()

    def explota(self, ahora, limite):
        raise RuntimeError("base caida")
    monkeypatch.setattr(Repositorio, "listar_grabaciones_vencidas", explota)
    assert grabaciones.purgar_si_toca(repo, almacen_fake, AHORA) is None                  # se ignora: subir o listar sigue andando
