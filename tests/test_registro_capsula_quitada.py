"""Si el profesional quita la cápsula mientras la persona hace el ejercicio, lo que hizo no se pierde ni da error 500."""

import pytest

from app.repositories.registros import RegistrosMixin


class _Consulta:
    def __init__(self, tabla, accion, datos=None):
        self.tabla, self.accion, self.datos = tabla, accion, datos

    def select(self, *a, **k): return self
    def eq(self, *a, **k): return self
    def limit(self, *a, **k): return self

    def execute(self):
        if self.accion == "insert":
            self.tabla.intentos.append(dict(self.datos))
            if any(self.datos.get(c) for c in self.tabla.rotas):
                raise Exception('insert or update on table "Registros" violates foreign key constraint (23503)')
            if self.tabla.duplicada:
                raise Exception("duplicate key value violates unique constraint (23505)")
            return type("R", (), {"data": [dict(self.datos, id=1)]})()
        return type("R", (), {"data": []})()


class _Tabla:
    def __init__(self, rotas=(), duplicada=False):
        self.rotas, self.duplicada, self.intentos = rotas, duplicada, []

    def select(self, *a, **k): return _Consulta(self, "select")
    def insert(self, datos): return _Consulta(self, "insert", datos)


class _Existentes:
    """``select`` de una tabla de apoyo: devuelve la fila si el vinculo existe y nada si ya no (lo que mira ``_guardar_sin_vinculos_rotos``)."""
    def __init__(self, existe): self.existe = existe
    def select(self, *a, **k): return self
    def eq(self, *a, **k): return self
    def limit(self, *a, **k): return self
    def execute(self): return type("R", (), {"data": [{"id": 1}] if self.existe else []})()


class _Repo(RegistrosMixin):
    def __init__(self, tabla): self.tabla = tabla
    def _tabla(self, nombre):
        if nombre == "CapsulaEjercicios":
            return _Existentes("fk_id_item_capsula" not in self.tabla.rotas)
        return self.tabla
    def get_asignacion(self, id_asignacion): return None if "fk_id_asignacion" in self.tabla.rotas else {"id": id_asignacion}
    def get_capsula(self, id_capsula): return None if "fk_id_capsula" in self.tabla.rotas else {"id": id_capsula}


DATOS = {"fk_id_paciente": 1, "fk_id_ejercicio": 2, "sesion_camara": "uuid-1", "iniciado_en": "2026-01-01T00:00:00+00:00",
         "finalizado_en": "2026-01-01T00:01:00+00:00", "motivo_fin": "finalizada", "repeticiones": 5,
         "fk_id_capsula": 7, "fk_id_item_capsula": 8, "fk_id_asignacion": 9}


@pytest.mark.parametrize("rota", ["fk_id_asignacion", "fk_id_capsula", "fk_id_item_capsula"])
def test_si_el_vinculo_ya_no_existe_se_guarda_igual_soltando_solo_ese_vinculo(rota):
    tabla = _Tabla(rotas=(rota,))
    fila, creado = _Repo(tabla).guardar_registro_de_camara(dict(DATOS))
    assert creado is True and fila["repeticiones"] == 5
    assert len(tabla.intentos) == 2
    ultimo = tabla.intentos[-1]
    for vinculo in ("fk_id_asignacion", "fk_id_capsula", "fk_id_item_capsula"):
        assert (ultimo[vinculo] is None) == (vinculo == rota), vinculo                  # solo se suelta lo que se rompio
    assert ultimo["fk_id_paciente"] == 1 and ultimo["fk_id_ejercicio"] == 2           # lo demás queda intacto


def test_un_error_de_llave_ajena_que_no_es_de_la_capsula_no_se_traga():
    tabla = _Tabla(rotas=("fk_id_paciente",))                                         # p. ej. la persona fue eliminada
    with pytest.raises(Exception, match="foreign key"):
        _Repo(tabla).guardar_registro_de_camara(dict(DATOS))
    assert len(tabla.intentos) == 1                                                   # los vinculos de la capsula existen: no se disimula nada


def test_sin_vinculos_de_capsula_un_error_de_llave_ajena_sigue_siendo_error():
    tabla = _Tabla(rotas=("fk_id_paciente",))
    datos = {**DATOS, "fk_id_capsula": None, "fk_id_item_capsula": None, "fk_id_asignacion": None}
    with pytest.raises(Exception, match="foreign key"):
        _Repo(tabla).guardar_registro_de_camara(datos)
    assert len(tabla.intentos) == 1
