"""HU-08 / HU-10: capsulas de entrenamiento (reglas puras y pantallas). El guardado atomico real contra
Postgres se prueba en tests/test_integracion_capsulas.py."""

import pytest

from app.services import capsulas as reglas
from tests.conftest import KINE_A, KINE_B, texto

# ------------------------------------------------------------- datos de apoyo
FUERZA = {"id": 22, "nombre": "Fortalecimiento del frente de la rodilla", "tipo": "fortalecimiento",
          "unidad_dosis": "repeticiones", "por_lado": True, "usa_tobillera": True, "cantidad_base": 10,
          "descanso_base_seg": 60}
SENTARSE = {"id": 21, "nombre": "Sentarse y pararse", "tipo": "equilibrio", "unidad_dosis": "repeticiones",
            "por_lado": False, "usa_tobillera": False, "cantidad_base": 10, "descanso_base_seg": 0}
UNA_PIERNA = {"id": 23, "nombre": "Pararse sobre una pierna", "tipo": "equilibrio", "unidad_dosis": "segundos",
              "por_lado": True, "usa_tobillera": False, "cantidad_base": 10, "descanso_base_seg": 0}
CATALOGO = {e["id"]: e for e in (FUERZA, SENTARSE, UNA_PIERNA)}
NIVELES = {21: {"A": {"nivel": "A", "cantidad": 5, "series": 1, "apoyo": "dos_manos"},
                "C": {"nivel": "C", "cantidad": 10, "series": 1, "apoyo": "sin_apoyo"}}}


def item(id_, series=1, cantidad=10, descanso=0):
    return {"fk_id_ejercicio": id_, "series": series, "cantidad": cantidad, "descanso_seg": descanso}


# ---------------------------------------------------------------- reglas puras
def test_la_fuerza_se_hace_despacio_segun_el_manual_y_cuenta_ambos_lados():
    # 2 series x 10 repeticiones x 7 s (2,5 s subir + 4,5 s bajar) x 2 piernas + 60 s de descanso entre series
    d = reglas.duracion_estimada([item(22, 2, 10, 60)], CATALOGO)
    assert d.segundos == 2 * 10 * 7 * 2 + 60 and not d.aproximada and d.minutos == 6


def test_los_segundos_y_minutos_son_exactos():
    assert reglas.duracion_estimada([item(23, 1, 10)], CATALOGO).segundos == 20      # 10 s por cada pierna
    assert not reglas.duracion_estimada([item(23, 1, 10)], CATALOGO).aproximada


def test_lo_que_el_manual_no_da_se_marca_como_aproximado():
    d = reglas.duracion_estimada([item(21, 1, 10)], CATALOGO)
    assert d.segundos == 30 and d.aproximada                       # 3 s por repeticion: [PENDIENTE validar]
    assert reglas.duracion_texto(d) == "≈ 1 min"


def test_el_descanso_solo_cuenta_entre_series_y_lo_ilegible_vale_cero():
    assert reglas.duracion_estimada([item(21, 1, 10, 600)], CATALOGO).segundos == 30   # una serie: sin descanso
    assert reglas.duracion_estimada([{"fk_id_ejercicio": 21, "series": "x", "cantidad": ""}], CATALOGO).segundos == 0
    assert reglas.duracion_texto(reglas.duracion_estimada([], CATALOGO)) == "—"


def test_un_ejercicio_que_ya_no_existe_no_suma():
    assert reglas.duracion_estimada([item(999, 3, 10)], CATALOGO).segundos == 0


def test_la_dosis_propuesta_sale_de_la_tabla_4_o_de_la_cantidad_habitual():
    assert reglas.dosis_por_defecto(SENTARSE, NIVELES[21], "A") == {
        "series": "1", "cantidad": "5", "descanso_seg": "0", "nivel": "A", "apoyo": "dos_manos", "tobillera_kg": ""}
    habitual = reglas.dosis_por_defecto(FUERZA, {}, "")
    assert (habitual["cantidad"], habitual["descanso_seg"], habitual["tobillera_kg"]) == ("10", "60", "")
    assert reglas.dosis_por_defecto(SENTARSE, NIVELES[21], "B")["nivel"] == ""     # B no existe para este ejercicio


def test_mover_y_quitar_no_alteran_la_lista_original_y_respetan_los_extremos():
    original = ["a", "b", "c"]
    assert reglas.mover(original, 1, "subir") == ["b", "a", "c"] and original == ["a", "b", "c"]
    assert reglas.mover(original, 0, "subir") == original and reglas.mover(original, 2, "bajar") == original
    assert reglas.mover(original, 5, "bajar") == original and reglas.mover(original, 0, "saltar") == original
    assert reglas.quitar(original, 1) == ["a", "c"] and reglas.quitar(original, 9) == original


def test_errores_contra_el_catalogo():
    filas = [{"fkIdEjercicio": "999"}, {"fkIdEjercicio": "21", "nivel": "B"}, {"fkIdEjercicio": "21", "nivel": "C"},
             {"fkIdEjercicio": "21", "tobillera": "2"}, {"fkIdEjercicio": "22", "tobillera": "2"}]
    e = reglas.errores_contra_catalogo(filas, CATALOGO, NIVELES)
    assert e[0] == {"fkIdEjercicio": "Ese ejercicio ya no está en la biblioteca."}
    assert e[1] == {"nivel": "Ese nivel no existe para este ejercicio."} and 2 not in e
    assert e[3] == {"tobillera": "Este ejercicio no usa pesa de tobillo."} and 4 not in e


# ------------------------------------------------------------------- pantallas
@pytest.fixture
def biblioteca(fake_db):
    fake_db.db["Capsulas"], fake_db.db["CapsulaEjercicios"] = [], []     # empieza sin cápsulas
    fake_db.rows("Ejercicios").extend(
        [{**e, "fk_id_usuario": 1, "descripcion": "x", "equipamiento": "", "link_video": "", "tipo_evaluacion": None,
          "grupo_muscular": ""} for e in (FUERZA, SENTARSE, UNA_PIERNA)])
    fake_db.rows("EjercicioNiveles").extend({"fk_id_ejercicio": 21, **n} for n in NIVELES[21].values())
    return fake_db


def fila(i, ejercicio=21, **extra):
    base = {"series": "1", "cantidad": "10", "descanso": "0", "nivel": "", "apoyo": "", "tobillera": "", **extra}
    return {f"items-{i}-fkIdEjercicio": str(ejercicio), **{f"items-{i}-{k}": v for k, v in base.items()}}


def cuerpo(*filas, accion="guardar", nombre="Equilibrio y fuerza", objetivo="equilibrio", **extra):
    datos = {"nombre": nombre, "objetivo": objetivo, "notas": "", "accion": accion, **extra}
    for f in filas:
        datos.update(f)
    return datos


def capsula(fake_db, usuario=KINE_A, nombre="Mi cápsula", items=((21, 1, 10),)):
    id_ = max([c["id"] for c in fake_db.rows("Capsulas")] or [0]) + 1
    fake_db.rows("Capsulas").append({"id": id_, "fk_id_usuario": usuario, "nombre": nombre, "objetivo": "salud",
                                     "notas": None, "modificado_en": "2026-10-20T10:00:00+00:00"})
    for orden, (ej, series, cant) in enumerate(items, start=1):
        fake_db.rows("CapsulaEjercicios").append({"id": len(fake_db.rows("CapsulaEjercicios")) + 1, "fk_id_capsula": id_,
                                                  "fk_id_ejercicio": ej, "orden": orden * 10, "series": series,
                                                  "cantidad": cant, "descanso_seg": 0, "nivel": None, "apoyo": None,
                                                  "tobillera_kg": None})
    return id_


def test_la_lista_muestra_solo_las_capsulas_del_kinesiologo(kine_a, biblioteca):
    capsula(biblioteca, KINE_A, "Mía")
    capsula(biblioteca, KINE_B, "Ajena")
    t = texto(kine_a.get("/capsulas"))
    assert "Mía" in t and "Ajena" not in t and "1 cápsula" in t


def test_sin_capsulas_la_lista_invita_a_crear_la_primera(kine_a, biblioteca):
    assert "Aún no tienes cápsulas" in texto(kine_a.get("/capsulas"))


def test_el_administrador_no_entra_a_las_capsulas(admin, biblioteca):
    assert admin.get("/capsulas").status_code == 403 and admin.get("/capsulas/nueva").status_code == 403


def test_el_compositor_ofrece_los_ejercicios_agrupados_por_categoria(kine_a, biblioteca):
    t = texto(kine_a.get("/capsulas/nueva"))
    assert '<optgroup label="Fortalecimiento">' in t and '<optgroup label="Equilibrio">' in t
    assert "La cápsula aún no tiene ejercicios" in t


def test_agregar_propone_la_dosis_del_nivel_y_no_guarda_nada(kine_a, biblioteca):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(accion="agregar", nuevoEjercicio="21", nuevoNivel="A"))
    t = texto(r)
    assert r.status_code == 200 and 'name="items-0-cantidad"' in t and 'value="5"' in t
    assert '<option value="dos_manos" selected>' in t and '<option value="A" selected>' in t
    assert biblioteca.rows("Capsulas") == []


def test_agregar_con_un_nivel_que_el_ejercicio_no_tiene_avisa_y_usa_la_dosis_habitual(kine_a, biblioteca):
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(accion="agregar", nuevoEjercicio="21", nuevoNivel="D")))
    assert "no tiene nivel D" in t and 'name="items-0-cantidad"' in t


def test_agregar_sin_elegir_ejercicio_avisa(kine_a, biblioteca):
    assert "Elige un ejercicio de la lista" in texto(kine_a.post("/capsulas/nueva", data=cuerpo(accion="agregar")))


def test_subir_bajar_y_quitar_reordenan_lo_escrito_sin_perderlo(kine_a, biblioteca):
    base = (fila(0, 21, cantidad="5"), fila(1, 23, cantidad="30"))
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(*base, accion="subir:1")))
    assert t.index('name="items-0-fkIdEjercicio" value="23"') < t.index('name="items-1-fkIdEjercicio" value="21"')
    assert 'value="30"' in t and 'value="5"' in t
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(*base, accion="quitar:0")))
    assert 'name="items-1-fkIdEjercicio"' not in t and 'value="23"' in t
    assert biblioteca.rows("Capsulas") == []


def test_el_boton_por_defecto_del_formulario_es_guardar_no_una_accion_de_fila(kine_a, biblioteca):
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(fila(0), accion="agregar", nuevoEjercicio="23")))
    assert t.index('value="guardar"') < t.index('value="subir:0"')


def test_guardar_persiste_la_secuencia_final_en_una_sola_operacion(kine_a, biblioteca):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 23, series="1", cantidad="30", descanso="0"),
                                                   fila(1, 21, series="2", cantidad="5", nivel="A", apoyo="dos_manos")))
    assert r.status_code == 302 and r.headers["Location"].endswith("/capsulas")
    (cap,) = biblioteca.rows("Capsulas")
    assert (cap["nombre"], cap["objetivo"], cap["fk_id_usuario"]) == ("Equilibrio y fuerza", "equilibrio", KINE_A)
    items = biblioteca.rows("CapsulaEjercicios")
    assert [(i["fk_id_ejercicio"], i["orden"], i["series"], i["cantidad"], i["nivel"], i["apoyo"]) for i in items] == \
           [(23, 10, 1, 30, None, None), (21, 20, 2, 5, "A", "dos_manos")]


def test_guardar_una_capsula_sin_ejercicios_se_rechaza(kine_a, biblioteca):
    r = kine_a.post("/capsulas/nueva", data=cuerpo())
    assert r.status_code == 400 and "Agrega al menos un ejercicio a la cápsula." in texto(r)
    assert biblioteca.rows("Capsulas") == []


@pytest.mark.parametrize("campo, valor, mensaje", [
    ("series", "0", "Las series deben estar entre 1 y 10."), ("series", "11", "Las series deben estar entre 1 y 10."),
    ("series", "x", "Las series deben estar entre 1 y 10."), ("cantidad", "0", "La cantidad debe estar entre 1 y 999."),
    ("descanso", "601", "El descanso debe estar entre 0 y 600 segundos."), ("nivel", "Z", "Elige un nivel de la lista."),
    ("apoyo", "volando", "Elige un apoyo de la lista.")])
def test_guardar_valida_cada_campo_de_cada_fila_y_no_deja_nada_a_medias(kine_a, biblioteca, campo, valor, mensaje):
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 23), fila(1, 21, **{campo: valor})))
    assert r.status_code == 400 and mensaje in texto(r)
    assert biblioteca.rows("Capsulas") == [] and biblioteca.rows("CapsulaEjercicios") == []


def test_guardar_valida_nombre_y_objetivo(kine_a, biblioteca):
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(fila(0), nombre=" ", objetivo="otro")))
    assert "Ingresa el nombre de la cápsula." in t and "Selecciona un objetivo." in t


def test_guardar_rechaza_un_ejercicio_que_ya_no_esta_en_la_biblioteca_y_un_nivel_o_pesa_imposible(kine_a, biblioteca):
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 999), fila(1, 21, nivel="C", tobillera="2"))))
    assert "Ese ejercicio ya no está en la biblioteca." in t and "Este ejercicio no usa pesa de tobillo." in t
    assert biblioteca.rows("Capsulas") == []


def test_una_falla_de_la_base_no_pierde_lo_escrito(kine_a, biblioteca, monkeypatch):
    from app.repositories import Repositorio

    def romper(self, *a, **k):
        raise RuntimeError("base caída")
    monkeypatch.setattr(Repositorio, "guardar_capsula", romper)
    r = kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 23, cantidad="45")))
    assert r.status_code == 500 and "No pudimos guardar los cambios" in texto(r) and 'value="45"' in texto(r)


def test_editar_precarga_y_reemplaza_la_secuencia(kine_a, biblioteca):
    id_ = capsula(biblioteca, items=((21, 1, 10), (23, 1, 10)))
    t = texto(kine_a.get(f"/capsulas/{id_}/editar"))
    assert 'value="Mi cápsula"' in t and t.count('name="items-') >= 14 and 'name="items-1-fkIdEjercicio" value="23"' in t
    r = kine_a.post(f"/capsulas/{id_}/editar", data=cuerpo(fila(0, 23, cantidad="40"), nombre="Renombrada"))
    assert r.status_code == 302
    assert biblioteca.rows("Capsulas")[0]["nombre"] == "Renombrada"
    assert [(i["fk_id_ejercicio"], i["cantidad"]) for i in biblioteca.rows("CapsulaEjercicios")] == [(23, 40)]


def test_la_capsula_es_privada_ajena_da_403_e_inexistente_404(kine_a, biblioteca):
    ajena = capsula(biblioteca, KINE_B, "Ajena")
    for ruta in (f"/capsulas/{ajena}/editar",):
        assert kine_a.get(ruta).status_code == 403
        assert kine_a.post(ruta, data=cuerpo(fila(0))).status_code == 403
    assert kine_a.post(f"/capsulas/{ajena}/duplicar").status_code == 403
    assert kine_a.post(f"/capsulas/{ajena}/eliminar").status_code == 403
    assert kine_a.get("/capsulas/999/editar").status_code == 404
    assert biblioteca.rows("Capsulas")[0]["nombre"] == "Ajena" and len(biblioteca.rows("Capsulas")) == 1


def test_duracion_estimada_en_pantalla_se_calcula_y_no_se_pide(kine_a, biblioteca):
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 22, series="2", cantidad="10", descanso="60"), accion="subir:0")))
    assert "6 min" in t and "≈" not in t                  # fuerza por lado: todos los tiempos vienen del manual
    t = texto(kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 21), accion="subir:0")))
    assert "≈ 1 min" in t and "aproximada" in t           # repeticiones de equilibrio: [PENDIENTE validar]


# ------------------------------------------------------------- HU-10: duplicar
def test_duplicar_copia_la_secuencia_completa_y_deja_la_original_intacta(kine_a, biblioteca):
    id_ = capsula(biblioteca, items=((21, 2, 5), (23, 1, 30)))
    r = kine_a.post(f"/capsulas/{id_}/duplicar")
    nueva = biblioteca.rows("Capsulas")[-1]
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/capsulas/{nueva['id']}/editar")
    assert nueva["nombre"] == "Mi cápsula (copia)" and nueva["id"] != id_ and nueva["fk_id_usuario"] == KINE_A
    copiados = [(i["fk_id_ejercicio"], i["series"], i["cantidad"]) for i in biblioteca.rows("CapsulaEjercicios")
                if i["fk_id_capsula"] == nueva["id"]]
    assert copiados == [(21, 2, 5), (23, 1, 30)]


def test_editar_la_copia_no_altera_la_original(kine_a, biblioteca):
    id_ = capsula(biblioteca, items=((21, 2, 5),))
    kine_a.post(f"/capsulas/{id_}/duplicar")
    copia = biblioteca.rows("Capsulas")[-1]["id"]
    kine_a.post(f"/capsulas/{copia}/editar", data=cuerpo(fila(0, 23, cantidad="99"), nombre="Otra"))
    original = [(i["fk_id_ejercicio"], i["cantidad"]) for i in biblioteca.rows("CapsulaEjercicios") if i["fk_id_capsula"] == id_]
    assert original == [(21, 5)] and biblioteca.rows("Capsulas")[0]["nombre"] == "Mi cápsula"


def test_editar_una_capsula_en_uso_conserva_el_id_de_cada_ejercicio(kine_a, biblioteca):
    """Si el guardado reinsertara los ejercicios, el avance de hoy del paciente (que apunta a ellos) se perderia."""
    id_ = capsula(biblioteca, items=((21, 1, 10), (23, 1, 10), (21, 2, 8)))
    antes = {(i["fk_id_ejercicio"], i["series"]): i["id"] for i in biblioteca.rows("CapsulaEjercicios")}
    kine_a.post(f"/capsulas/{id_}/editar", data=cuerpo(fila(0, 23, cantidad="15"), fila(1, 21, cantidad="12"), fila(2, 21, series="2", cantidad="8"),
                                                       fila(3, 23)))
    despues = sorted(biblioteca.rows("CapsulaEjercicios"), key=lambda i: i["orden"])
    assert [(i["fk_id_ejercicio"], i["cantidad"]) for i in despues] == [(23, 15), (21, 12), (21, 8), (23, 10)]
    assert [i["id"] for i in despues][:3] == [antes[(23, 1)], antes[(21, 1)], antes[(21, 2)]]       # los tres de antes, mismos ids
    assert despues[3]["id"] not in antes.values()                                                     # el nuevo es nuevo
    kine_a.post(f"/capsulas/{id_}/editar", data=cuerpo(fila(0, 21)))
    assert [i["id"] for i in biblioteca.rows("CapsulaEjercicios")] == [antes[(21, 1)]]               # el resto se quito


def test_editar_una_capsula_en_uso_avisa_cuantos_pacientes_la_ven_y_si_algo_no_es_apto(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    biblioteca.rows("AsignacionesCapsula").append({"id": 1, "fk_id_capsula": id_, "fk_id_paciente": 1, "fecha_inicio": "2000-01-01",
                                                   "fecha_termino": "2999-01-01", "frecuencia_semanal": 3})
    limitacion = biblioteca.rows("Pacientes")[0]["fk_id_limitacion"]
    biblioteca.rows("EjercicioIncompatibilidades").append({"fk_id_ejercicio": 23, "fk_id_limitacion": limitacion, "motivo": "carga"})
    t = texto(kine_a.post(f"/capsulas/{id_}/editar", data=cuerpo(fila(0, 21), fila(1, 23)), follow_redirects=True))
    assert "1 paciente usa esta cápsula" in t and "Pararse sobre una pierna" in t and "no apto" in t


# -------------------------------------------------------------------- eliminar
def test_eliminar_borra_la_capsula_y_sus_ejercicios(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    r = kine_a.post(f"/capsulas/{id_}/eliminar")
    assert r.status_code == 302 and biblioteca.rows("Capsulas") == [] and biblioteca.rows("CapsulaEjercicios") == []


def _asignar_a_mano(fake, id_capsula, inicio, termino, id_=None, paciente=1):
    fake.rows("AsignacionesCapsula").append({"id": id_ or len(fake.rows("AsignacionesCapsula")) + 1, "fk_id_capsula": id_capsula,
                                             "fk_id_paciente": paciente, "fecha_inicio": inicio, "fecha_termino": termino,
                                             "frecuencia_semanal": 3})


def _dia(n):
    from datetime import timedelta
    from app.utils import formato
    return (formato.hoy() + timedelta(days=n)).isoformat()


def test_una_capsula_con_un_paciente_en_curso_se_puede_eliminar_y_se_archiva(kine_a, biblioteca):
    """BUG 5 de Juan: antes decia «no se puede eliminar: esta o estuvo asignada». Ahora siempre se puede."""
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(30))
    t = texto(kine_a.post(f"/capsulas/{id_}/eliminar", follow_redirects=True))
    assert "eliminada" in t and "1 paciente dejó de verla" in t and "no se puede eliminar" not in t
    (c,) = biblioteca.rows("Capsulas")
    assert c["archivada_en"]                                  # se conserva: los resultados pasados apuntan a ella
    assert len(biblioteca.rows("CapsulaEjercicios")) == 1
    (a,) = biblioteca.rows("AsignacionesCapsula")
    assert a["fecha_termino"] == _dia(-1)                     # el paciente deja de verla YA (no al final del dia)
    assert "Mi cápsula" not in texto(kine_a.get("/capsulas"))  # ya no se lista


def test_eliminar_quita_las_futuras_y_conserva_el_historial_pasado(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-90), _dia(-60), id_=1)        # historial
    _asignar_a_mano(biblioteca, id_, _dia(10), _dia(40), id_=2)          # futura
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(5), id_=3, paciente=2)   # otro paciente en curso
    kine_a.post(f"/capsulas/{id_}/eliminar")
    assert {a["id"]: a["fecha_termino"] for a in biblioteca.rows("AsignacionesCapsula")} == {1: _dia(-60), 3: _dia(-1)}
    assert biblioteca.rows("Capsulas")[0]["archivada_en"]


def test_eliminar_dos_veces_seguidas_no_rompe(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(30))
    assert kine_a.post(f"/capsulas/{id_}/eliminar").status_code == 302
    assert kine_a.post(f"/capsulas/{id_}/eliminar").status_code == 404      # ya no existe para el kinesiologo
    assert len(biblioteca.rows("Capsulas")) == 1


def test_una_capsula_archivada_no_se_edita_ni_se_duplica_ni_se_asigna(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-60), _dia(-30))
    kine_a.post(f"/capsulas/{id_}/eliminar")
    assert kine_a.get(f"/capsulas/{id_}/editar").status_code == 404
    assert kine_a.post(f"/capsulas/{id_}/duplicar").status_code == 404
    r = kine_a.post("/paciente/1/programa", data={"fkIdCapsula": str(id_), "fechaInicio": _dia(0), "fechaTermino": _dia(10),
                                                  "frecuenciaSemanal": "3"})
    assert r.status_code == 400 and "Selecciona una de tus cápsulas" in texto(r)
    assert len(biblioteca.rows("AsignacionesCapsula")) == 1


def test_el_paciente_no_ve_la_capsula_eliminada(app, biblioteca):
    from app.repositories import get_repo
    from app.services import plan_paciente
    from app.utils import formato
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(30))
    assert plan_paciente.plan_de_hoy(get_repo(), 1, formato.hoy()) is not None
    biblioteca.rows("Capsulas")[0]["archivada_en"] = "2026-12-21T10:00:00+00:00"        # carrera: archivada con la asignacion viva
    assert plan_paciente.plan_de_hoy(get_repo(), 1, formato.hoy()) is None


def test_la_lista_avisa_cuantos_pacientes_usan_la_capsula(kine_a, biblioteca):
    id_ = capsula(biblioteca)
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(30), id_=1, paciente=1)
    _asignar_a_mano(biblioteca, id_, _dia(-5), _dia(30), id_=2, paciente=2)
    html = kine_a.get("/capsulas").get_data(as_text=True)
    assert "dejarán de verla de inmediato" in html and "La usan 2 pacientes" in html


def test_las_acciones_quedan_auditadas(kine_a, biblioteca):
    kine_a.post("/capsulas/nueva", data=cuerpo(fila(0, 23)))
    acciones = {e["accion"] for e in biblioteca.rows("Auditoria")}
    assert "capsulas.nueva" in acciones


def test_la_navegacion_ofrece_las_capsulas_al_kinesiologo(kine_a, admin):
    assert "/capsulas" in kine_a.get("/kinesiologo_main").get_data(as_text=True)
