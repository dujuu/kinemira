"""Acceso a datos de las capsulas de entrenamiento.

Guardar y duplicar son funciones SQL (``rpc``): Postgres las ejecuta en una sola transaccion, asi
una capsula se guarda completa o no se guarda."""

from app.repositories.base import _filas, _primera


def _escalar(respuesta):
    """Valor que devuelve una funcion SQL escalar (``rpc``)."""
    datos = getattr(respuesta, "data", None)
    return datos[0] if isinstance(datos, list) and datos else datos


class CapsulasMixin:
    """Capsulas privadas de cada kinesiologo y sus ejercicios con dosis."""

    def get_capsula(self, id):
        if id is None:
            return None
        return _primera(self._tabla("Capsulas").select("*").eq("id", id).limit(1).execute())

    def listar_capsulas_de(self, id_usuario):
        """Capsulas del usuario (sin las archivadas), la editada mas recientemente primero."""
        filas = _filas(self._tabla("Capsulas").select("*").eq("fk_id_usuario", id_usuario).is_("archivada_en", "null").execute())
        return sorted(filas, key=lambda c: (str(c.get("modificado_en") or ""), c.get("id") or 0), reverse=True)

    def listar_items_de_capsula(self, id_capsula):
        """Ejercicios de la capsula en su orden."""
        return self.listar_items_de_capsulas([id_capsula]).get(id_capsula, [])

    def listar_items_de_capsulas(self, ids):
        """``{id_capsula: [items en orden]}`` para varias capsulas con una sola consulta."""
        ids = list(ids)
        if not ids:
            return {}
        filas = _filas(self._tabla("CapsulaEjercicios").select("*").in_("fk_id_capsula", ids).execute())
        por_capsula = {i: [] for i in ids}
        for fila in sorted(filas, key=lambda f: (f.get("orden") or 0, f.get("id") or 0)):
            por_capsula.setdefault(fila["fk_id_capsula"], []).append(fila)
        return por_capsula

    def guardar_capsula(self, id_capsula, id_usuario, datos):
        """Crea (``id_capsula`` None) o reemplaza una capsula con todos sus ejercicios; devuelve su id.

        ``datos`` = ``{nombre, objetivo, notas, items}``. Atomico: si algo falla no queda nada a medias."""
        respuesta = self.cliente.rpc("guardar_capsula", {
            "p_id": id_capsula, "p_usuario": id_usuario, "p_nombre": datos["nombre"],
            "p_objetivo": datos.get("objetivo") or None, "p_notas": datos.get("notas") or None,
            "p_items": datos["items"],
        }).execute()
        return _escalar(respuesta)

    def duplicar_capsula(self, id_capsula, id_usuario, nombre=None):
        """Copia profunda y atomica; la copia nace sin asignar. Devuelve el id de la copia."""
        respuesta = self.cliente.rpc("duplicar_capsula", {
            "p_id": id_capsula, "p_usuario": id_usuario, "p_nombre": nombre}).execute()
        return _escalar(respuesta)

    def eliminar_capsula(self, id_capsula):
        self._tabla("Capsulas").delete().eq("id", id_capsula).execute()

    def archivar_capsula(self, id_capsula, instante):
        """«Elimina» una capsula que ya tiene historial: deja de listarse y de poder asignarse, pero la fila (y sus
        ejercicios) se conserva porque los resultados y asignaciones pasadas apuntan a ella."""
        self._tabla("Capsulas").update({"archivada_en": instante}).eq("id", id_capsula).execute()

    def contar_asignaciones_de_capsula(self, id_capsula):
        return len(_filas(self._tabla("AsignacionesCapsula").select("id").eq("fk_id_capsula", id_capsula).execute()))
