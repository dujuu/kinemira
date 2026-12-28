"""HU-23 (evolucion en la ficha) y HU-25 (observaciones y ajuste del plan sin perder el historial)."""

from datetime import datetime, timedelta, timezone

from app.utils import formato
from tests.conftest import KINE_A, texto
from tests.test_programa import con_capsulas, dia, guardar  # noqa: F401  (fixture y ayudas del programa)

URL = "/paciente/1?pestana=evolucion"


def registro(fake_db, dias_atras, repeticiones, bruscos=0, ejercicio=9, medicion="camara", duracion=None, capsula=None, modo=None):
    fin = datetime.now(timezone.utc) - timedelta(days=dias_atras, hours=1)
    fake_db.rows("Registros").append({
        "id": 500 + len(fake_db.rows("Registros")), "fk_id_paciente": 1, "fk_id_ejercicio": ejercicio, "medicion": medicion,
        "repeticiones": repeticiones, "duracion": duracion, "movimientos_bruscos": bruscos, "repeticiones_incompletas": 0,
        "alertas_asimetria": 0, "finalizado_en": fin.isoformat(), "fk_id_capsula": capsula, "detalle": {}, "modo": modo})


# ----------------------------------------------------------------------------------- evolucion (HU-23)
def test_sin_resultados_la_pestana_lo_dice_en_simple(kine_a):
    t = texto(kine_a.get(URL))
    assert "Evolución de" in t and "Aún no hay resultados medidos" in t


def test_con_dos_sesiones_muestra_los_datos_sin_sugerir_tendencia(kine_a, fake_db):
    registro(fake_db, 3, 5)
    registro(fake_db, 1, 9)
    t = texto(kine_a.get(URL))
    assert "<svg" in t and "sin tendencia" in t and "Con tres sesiones o más" in t
    assert "Mejoró" not in t and "Bajó" not in t
    # Solo los puntos del gráfico del ejercicio (la barra de navegación trae su propio logo con círculos y el rendimiento general, el suyo)
    grafico = t[t.index('id="serie-1"'):]
    grafico = grafico[grafico.index('class="gt-serie"'):]
    grafico = grafico[:grafico.index("</svg>")]
    assert grafico.count("<circle") == 2 and "<polyline" in grafico


def test_desde_tres_sesiones_dice_si_mejoro_o_bajo(kine_a, fake_db):
    for dias, reps in ((4, 6), (3, 6), (1, 12)):
        registro(fake_db, dias, reps)
    t = texto(kine_a.get(URL))
    assert "Mejoró respecto de las sesiones anteriores" in t and "sin tendencia" not in t


def test_el_deterioro_tambien_se_dice(kine_a, fake_db):
    for dias, reps in ((4, 12), (3, 12), (1, 5)):
        registro(fake_db, dias, reps)
    assert "Bajó respecto de las sesiones anteriores" in texto(kine_a.get(URL))


def test_la_tabla_acompana_al_grafico_para_quien_no_lo_ve(kine_a, fake_db):
    registro(fake_db, 2, 7)
    t = texto(kine_a.get(URL))
    assert 'role="img"' in t and "aria-label=" in t and "<th scope=\"col\">Fecha</th>" in t and "<td>7</td>" in t


def test_la_evolucion_es_solo_del_kinesiologo_del_paciente(login_as, fake_db):
    assert login_as("kineb").get(URL).status_code == 403
    assert login_as("paciente").get(URL).status_code == 302  # su sesion no existe en la zona del personal (app/zonas.py): llega como anonimo y va al login


# ----------------------------------------------------------------------------------- observaciones (HU-25)
def test_se_guarda_una_observacion_fechada_hoy_y_queda_a_la_vista(kine_a, fake_db):
    r = kine_a.post("/paciente/1/observaciones", data={"texto": "  Mejor equilibrio, pide apoyo menos veces.  "})
    assert r.status_code == 302 and r.headers["Location"].endswith("pestana=evolucion")
    (o,) = fake_db.rows("Observaciones")
    assert (o["fk_id_paciente"], o["fk_id_usuario"], o["fecha"], o["texto"]) == (1, KINE_A, formato.hoy().isoformat(),
                                                                                  "Mejor equilibrio, pide apoyo menos veces.")
    assert "Mejor equilibrio, pide apoyo menos veces." in texto(kine_a.get(URL))


def test_una_observacion_vacia_o_demasiado_larga_se_rechaza(kine_a, fake_db):
    assert kine_a.post("/paciente/1/observaciones", data={"texto": "   "}).status_code == 400
    r = kine_a.post("/paciente/1/observaciones", data={"texto": "x" * 1001})
    assert r.status_code == 400 and "no puede superar los 1000" in texto(r)
    assert fake_db.rows("Observaciones") == []


def test_una_observacion_no_ejecuta_html(kine_a, fake_db):
    kine_a.post("/paciente/1/observaciones", data={"texto": "<script>alert(1)</script>"})
    t = texto(kine_a.get(URL))
    assert "<script>alert(1)</script>" not in t and "&lt;script&gt;" in t


def test_no_se_anota_sobre_un_paciente_ajeno(login_as, fake_db):
    assert login_as("kineb").post("/paciente/1/observaciones", data={"texto": "x"}).status_code == 403
    assert login_as("paciente").post("/paciente/1/observaciones", data={"texto": "x"}).status_code == 302
    assert fake_db.rows("Observaciones") == []


def test_las_observaciones_no_se_editan_ni_se_borran_desde_la_aplicacion(app):
    rutas = {(r.rule, m) for r in app.url_map.iter_rules() for m in r.methods if "observaci" in r.rule}
    anotar, anular = "/paciente/<int:id_paciente>/observaciones", "/paciente/<int:id_paciente>/observaciones/<int:id_observacion>/anular"
    assert rutas == {(r, m) for r in (anotar, anular) for m in ("POST", "OPTIONS")}      # anular no borra: queda tachada con su motivo


# ------------------------------------------------------------------------------- ajustar el plan (HU-25)
def test_ajustar_copia_la_capsula_cierra_la_vieja_hoy_y_asigna_la_copia_desde_manana(kine_a, con_capsulas):
    con_capsulas.rows("CapsulaEjercicios").append({"id": 1, "fk_id_capsula": 2, "fk_id_ejercicio": 9, "orden": 10, "series": 2, "cantidad": 5})
    guardar(con_capsulas, 2, dia(-10), dia(20), id_=1)
    antes = len(con_capsulas.rows("Capsulas"))
    r = kine_a.post("/paciente/1/programa/ajustar")
    assert r.status_code == 302 and "/capsulas/" in r.headers["Location"] and r.headers["Location"].endswith("/editar")
    capsulas = con_capsulas.rows("Capsulas")
    assert len(capsulas) == antes + 1
    nueva = capsulas[-1]
    assert "ajuste" in nueva["nombre"] and nueva["fk_id_usuario"] == KINE_A and r.headers["Location"].endswith(f"/capsulas/{nueva['id']}/editar")
    vieja, copia = con_capsulas.rows("AsignacionesCapsula")
    assert vieja["fecha_termino"] == dia(0) and vieja["fk_id_capsula"] == 2                  # la anterior termina hoy, no se borra
    assert (copia["fk_id_capsula"], copia["fecha_inicio"], copia["fk_id_paciente"]) == (nueva["id"], dia(1), 1)
    assert [i["cantidad"] for i in con_capsulas.rows("CapsulaEjercicios") if i["fk_id_capsula"] == nueva["id"]] == [5]


def test_ajustar_conserva_el_historial_de_lo_que_hizo_bajo_el_plan_anterior(kine_a, con_capsulas):
    guardar(con_capsulas, 2, dia(-10), dia(20), id_=1)
    registro(con_capsulas, 2, 8, capsula=2)
    kine_a.post("/paciente/1/programa/ajustar")
    (reg,) = con_capsulas.rows("Registros")
    assert reg["fk_id_capsula"] == 2 and reg["repeticiones"] == 8                            # sigue apuntando al plan de entonces
    assert any(c["id"] == 2 for c in con_capsulas.rows("Capsulas"))
    t = texto(kine_a.get("/paciente/1?pestana=programa"))
    assert "Equilibrio base" in t                                                            # la asignacion vieja sigue en el historial


def test_sin_capsula_vigente_no_hay_nada_que_ajustar(kine_a, con_capsulas):
    r = kine_a.post("/paciente/1/programa/ajustar", follow_redirects=True)
    assert "no tiene una cápsula vigente que ajustar" in texto(r) and con_capsulas.rows("AsignacionesCapsula") == []


def test_no_se_ajusta_el_plan_de_un_paciente_ajeno(login_as, con_capsulas):
    guardar(con_capsulas, 2, dia(-10), dia(20), id_=1)
    assert login_as("kineb").post("/paciente/1/programa/ajustar").status_code == 403
    assert login_as("paciente").post("/paciente/1/programa/ajustar").status_code == 302
    assert len(con_capsulas.rows("AsignacionesCapsula")) == 1


def test_la_pestana_ofrece_ajustar_el_plan_vigente(kine_a, con_capsulas):
    assert ">Ajustar el plan</button>" not in texto(kine_a.get(URL))
    guardar(con_capsulas, 2, dia(-10), dia(20), id_=1)
    t = texto(kine_a.get(URL))
    assert ">Ajustar el plan</button>" in t and "Equilibrio base" in t and "Ajustar no borra nada" in t
