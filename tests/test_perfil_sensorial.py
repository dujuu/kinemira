"""Perfil sensorial: que ayudas se encienden segun cuanto ve y cuanto oye la persona, y que le avisa el sistema al kinesiologo."""

import pytest

from app.services import perfil_sensorial as ps


def persona(vision="normal", audicion="normal", **extra):
    return {"vision": vision, "audicion": audicion, **extra}


APAGADAS = {"leer_instrucciones": False, "guia_encuadre": False, "manejo_sin_pantalla": False, "avisos_visuales": False,
            "texto_grande": False, "acompanante": False, "velocidad_voz": None}


def test_con_los_dos_sentidos_normales_nada_cambia_respecto_de_siempre():
    a = ps.ayudas(persona())
    assert a == {"vision": "normal", "audicion": "normal", "voz": True, **APAGADAS}


@pytest.mark.parametrize("paciente", [None, {}, {"vision": None, "audicion": None}, {"vision": "rara", "audicion": 5}])
def test_una_fila_antigua_o_con_valores_raros_se_trata_como_normal(paciente):
    a = ps.ayudas(paciente)
    assert a["vision"] == "normal" and a["audicion"] == "normal" and a["voz"] is True and not a["texto_grande"]


def test_la_voz_que_el_kinesiologo_apaga_se_respeta_aunque_la_persona_no_vea():
    a = ps.ayudas(persona("ausente", guia_por_voz=False))
    assert a["voz"] is False and not a["leer_instrucciones"] and not a["guia_encuadre"]          # no se vuelve a encender sola


def test_quien_no_ve_recibe_la_lectura_del_ejercicio_el_encuadre_por_voz_y_manejo_sin_pantalla():
    a = ps.ayudas(persona("ausente"))
    assert a["voz"] and a["leer_instrucciones"] and a["guia_encuadre"] and a["manejo_sin_pantalla"] and not a["texto_grande"]


def test_quien_ve_poco_recibe_letra_grande_y_nada_mas():
    assert ps.ayudas(persona("reducida")) == {"vision": "reducida", "audicion": "normal", "voz": True, **APAGADAS, "texto_grande": True}


def test_quien_no_oye_no_usa_la_voz_y_ve_los_avisos_mas_grandes():
    a = ps.ayudas(persona(audicion="ausente"))
    assert a["voz"] is False and a["avisos_visuales"] and not a["leer_instrucciones"] and not a["acompanante"]


def test_quien_oye_con_dificultad_mantiene_la_voz_mas_lenta_y_con_avisos_visuales():
    a = ps.ayudas(persona(audicion="reducida"))
    assert a["voz"] is True and a["velocidad_voz"] == ps.VELOCIDAD_VOZ_AUDICION_REDUCIDA < 0.9 and a["avisos_visuales"]


def test_quien_no_ve_ni_oye_necesita_acompanante_y_ninguna_ayuda_depende_de_la_voz():
    a = ps.ayudas(persona("ausente", "ausente"))
    assert a["acompanante"] and a["voz"] is False and not (a["leer_instrucciones"] or a["guia_encuadre"] or a["manejo_sin_pantalla"])
    assert a["avisos_visuales"]


def test_las_ayudas_son_solo_valores_simples_porque_viajan_al_navegador():
    for v in ps.NIVELES:
        for au in ps.NIVELES:
            assert all(isinstance(x, (str, bool, float, type(None))) for x in ps.ayudas(persona(v, au)).values())


# ------------------------------------------------------------------------------------------------ avisos al kinesiologo
def test_sin_limitaciones_sensoriales_no_hay_avisos():
    assert ps.advertencias(persona(), ("equilibrio", "caminata")) == []


def test_quien_no_ve_y_tiene_equilibrio_o_caminata_en_el_plan_recibe_el_aviso_y_ningun_bloqueo():
    (aviso,) = ps.advertencias(persona("ausente"), ("fortalecimiento", "equilibrio", "equilibrio", "caminata"))
    assert "caminata y equilibrio" in aviso and "no lo impide" in aviso and "supervisada" in aviso
    assert ps.advertencias(persona("ausente"), ("fortalecimiento", "flexibilidad")) == []


def test_si_no_ve_y_la_voz_esta_apagada_se_le_avisa_al_kinesiologo_que_no_le_llega_nada():
    (aviso,) = ps.advertencias(persona("ausente", guia_por_voz=False), ())
    assert "desactivada" in aviso and "ninguna indicación" in aviso and "lector de pantalla" in aviso   # no asume que no tiene uno


def test_la_sordoceguera_recomienda_la_sesion_acompanada_y_no_promete_autonomia():
    (aviso,) = ps.advertencias(persona("ausente", "ausente"), ("equilibrio",))
    assert "No ve ni oye" in aviso and "supervisada" in aviso and "con acompañante" in aviso


def test_quien_no_oye_con_la_voz_activa_recibe_el_aviso_de_que_no_se_usa():
    (aviso,) = ps.advertencias(persona(audicion="ausente"), ())
    assert "no se usa" in aviso and "escrito" in aviso
    assert ps.advertencias(persona(audicion="ausente", guia_por_voz=False), ()) == []


def test_baja_vision_y_oir_con_dificultad_no_generan_avisos_porque_son_ayudas_no_riesgos():
    assert ps.advertencias(persona("reducida", "reducida"), ("equilibrio",)) == []
