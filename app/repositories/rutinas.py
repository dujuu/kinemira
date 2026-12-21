"""Acceso a datos de rutinas y de los ejercicios de cada rutina."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_RUTINA = ("fk_id_paciente", "titulo", "objetivo", "duracion", "notas", "creado_por")


class RutinasMixin:
    """Acceso a datos de rutinas y de los ejercicios de cada rutina"""

    def get_rutina(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Rutinas").select("*").eq("id", id).limit(1).execute())

    def listar_rutinas_de(self, id_paciente):
        return _filas(
            self._tabla("Rutinas").select("*").eq("fk_id_paciente", id_paciente).order("id").execute()
        )

    def crear_rutina(self, datos):
        return _primera(self._tabla("Rutinas").insert(_solo_permitidos(datos, CAMPOS_RUTINA)).execute())

    def actualizar_rutina(self, id, datos):
        cambios = _solo_permitidos(datos, ("titulo", "objetivo", "duracion", "notas"))   # la rutina no cambia de paciente
        return _primera(self._tabla("Rutinas").update(cambios).eq("id", id).execute())

    def eliminar_rutina(self, id):
        self._tabla("Rutinas").delete().eq("id", id).execute()

    def get_paciente_id_de_rutina(self, id_rutina):
        rutina = self.get_rutina(id_rutina)
        return rutina.get("fk_id_paciente") if rutina else None


    def _items_de_rutina(self, id_rutina):
        filas = _filas(self._tabla("RutinaEjercicios").select("*").eq("fk_id_rutina", id_rutina).execute())
        return sorted(filas, key=lambda i: (i.get("orden") or 0, i.get("id") or 0))

    def listar_ejercicios_de_rutina(self, id_rutina):
        """Items de la rutina en orden, cada uno con su ``ejercicio`` del catalogo."""
        items = self._items_de_rutina(id_rutina)
        if not items:
            return []
        catalogo = {e["id"]: e for e in self.listar_ejercicios()}
        return [{**i, "ejercicio": catalogo.get(i.get("fk_id_ejercicio"), {})} for i in items]

    def get_item_de_rutina(self, id_item):
        if id_item is None:
            return None
        return _primera(self._tabla("RutinaEjercicios").select("*").eq("id", id_item).limit(1).execute())

    def agregar_ejercicio_a_rutina(self, id_rutina, id_ejercicio):
        """Agrega al final; el mismo ejercicio puede repetirse."""
        from app.services.rutinas import orden_siguiente
        fila = {"fk_id_rutina": id_rutina, "fk_id_ejercicio": id_ejercicio,
                "orden": orden_siguiente(self._items_de_rutina(id_rutina))}
        return _primera(self._tabla("RutinaEjercicios").insert(fila).execute())

    def quitar_ejercicio_de_rutina(self, id_item):
        self._tabla("RutinaEjercicios").delete().eq("id", id_item).execute()

    def fijar_orden_de_item(self, id_item, orden):
        self._tabla("RutinaEjercicios").update({"orden": orden}).eq("id", id_item).execute()

    def renumerar_rutina(self, id_rutina, ids_en_orden):
        """Reescribe el orden de toda la rutina (10, 20, 30...) segun ``ids_en_orden``."""
        from app.services.rutinas import PASO
        for posicion, id_item in enumerate(ids_en_orden, start=1):
            self.fijar_orden_de_item(id_item, posicion * PASO)

    def contar_ejercicios_por_rutina(self, ids_rutinas):
        """``{id_rutina: cantidad}`` para las rutinas dadas (una sola consulta)."""
        if not ids_rutinas:
            return {}
        filas = _filas(self._tabla("RutinaEjercicios").select("fk_id_rutina").in_("fk_id_rutina", list(ids_rutinas)).execute())
        conteo = dict.fromkeys(ids_rutinas, 0)
        for fila in filas:
            conteo[fila["fk_id_rutina"]] = conteo.get(fila["fk_id_rutina"], 0) + 1
        return conteo

    def contar_registros_con_ejercicio(self, id_ejercicio):
        return len(_filas(self._tabla("Registros").select("id").eq("fk_id_ejercicio", id_ejercicio).execute()))

    def contar_rutinas_con_ejercicio(self, id_ejercicio):
        filas = _filas(self._tabla("RutinaEjercicios").select("fk_id_rutina").eq("fk_id_ejercicio", id_ejercicio).execute())
        return len({f["fk_id_rutina"] for f in filas})

    def contar_capsulas_con_ejercicio(self, id_ejercicio):
        """Cuantas capsulas (de cualquier kinesiologo) incluyen el ejercicio: ``CapsulaEjercicios`` lo protege con ``on delete restrict``."""
        filas = _filas(self._tabla("CapsulaEjercicios").select("fk_id_capsula").eq("fk_id_ejercicio", id_ejercicio).execute())
        return len({f["fk_id_capsula"] for f in filas})

    def contar_grabaciones_con_ejercicio(self, id_ejercicio):
        """Grabaciones vigentes del ejercicio: ``Grabaciones`` tambien lo protege con ``on delete restrict``."""
        return len(_filas(self._tabla("Grabaciones").select("id").eq("fk_id_ejercicio", id_ejercicio).execute()))
