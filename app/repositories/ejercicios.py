"""Acceso a datos de la biblioteca de ejercicios."""

from app.repositories.base import _filas, _limpiar_busqueda, _primera, _solo_permitidos

CAMPOS_EJERCICIO = (
    "fk_id_usuario", "tipo", "equipamiento", "grupo_muscular", "descripcion", "link_video", "nombre",
    "tipo_evaluacion", "unidad_dosis", "cantidad_base", "por_lado", "usa_tobillera", "descanso_base_seg",
)


class EjerciciosMixin:
    """Acceso a datos de la biblioteca de ejercicios"""

    def listar_ejercicios(self, q=None, tipo=None):
        """Biblioteca por categoria y nombre. ``q`` (ya normalizado: minusculas y sin tildes) busca por
        coincidencia parcial sobre la columna generada ``busqueda``; ``tipo`` filtra por categoria."""
        consulta = self._tabla("Ejercicios").select("*")
        termino = _limpiar_busqueda(q) if q else ""
        if termino:
            consulta = consulta.ilike("busqueda", f"%{termino}%")
        if tipo:
            consulta = consulta.eq("tipo", tipo)
        return _filas(consulta.order("tipo").order("nombre").order("id").execute())

    def listar_niveles(self):
        """Niveles A-D de la Tabla 4 de Otago de todos los ejercicios (pocas filas: una consulta)."""
        return _filas(self._tabla("EjercicioNiveles").select("*").order("fk_id_ejercicio").order("nivel").execute())

    def get_ejercicio(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Ejercicios").select("*").eq("id", id).limit(1).execute())

    def get_ejercicio_de_movimiento(self, tipo_evaluacion):
        """El ejercicio de la biblioteca que la camara mide como ``tipo_evaluacion`` (el de menor id si hay varios); None si ninguno."""
        if not tipo_evaluacion:
            return None
        return _primera(self._tabla("Ejercicios").select("*").eq("tipo_evaluacion", tipo_evaluacion).order("id").limit(1).execute())

    def listar_movimientos_con_ejercicio(self):
        """Los ``tipo_evaluacion`` que tienen al menos un ejercicio en la biblioteca, sin repetir y por orden alfabetico."""
        filas = _filas(self._tabla("Ejercicios").select("tipo_evaluacion").execute())
        return sorted({f["tipo_evaluacion"] for f in filas if f.get("tipo_evaluacion")})

    def crear_ejercicio(self, datos):
        fila = _solo_permitidos(datos, CAMPOS_EJERCICIO)
        return _primera(self._tabla("Ejercicios").insert(fila).execute())

    def actualizar_ejercicio(self, id, datos):
        cambios = _solo_permitidos(datos, CAMPOS_EJERCICIO)
        return _primera(self._tabla("Ejercicios").update(cambios).eq("id", id).execute())

    def eliminar_ejercicio(self, id):
        self._tabla("Ejercicios").delete().eq("id", id).execute()
