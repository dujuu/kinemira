"""Acceso a datos de los resultados de evaluacion con camara."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_REGISTRO = (
    "fk_id_paciente", "fk_id_rutina", "fk_id_ejercicio", "fk_id_sesion", "sesion_camara", "iniciado_en",
    "finalizado_en", "motivo_fin", "repeticiones", "duracion", "repeticiones_incompletas", "movimientos_bruscos",
    "alertas_asimetria", "rango_medio", "asimetria_maxima", "detalle", "fk_id_capsula", "fk_id_item_capsula",
    "fk_id_asignacion", "modo", "medicion", "repeticiones_objetivo", "serie",
)


VINCULOS_DE_CAPSULA = ("fk_id_capsula", "fk_id_item_capsula", "fk_id_asignacion")

PAGINA = 1000        # max_rows de la base (supabase/config.toml): una respuesta nunca trae mas filas que esto


def _todas(construir, tope):
    """Todas las filas de una consulta ORDENADA, pedidas por paginas, hasta ``tope``.

    La base corta cada respuesta en ``PAGINA`` filas sin avisar: con un solo ``limit(2000)`` un paciente con mas de 1000 series
    perdia, sin error, las mas recientes (la lista va de la mas antigua a la mas nueva). ``construir`` arma la consulta de
    cero en cada pagina: un constructor de consulta no se reutiliza entre llamadas."""
    filas = []
    while len(filas) < tope:
        pagina = _filas(construir().range(len(filas), len(filas) + PAGINA - 1).execute())
        filas += pagina
        if len(pagina) < PAGINA:
            break
    return filas[:tope]


class RegistrosMixin:
    """Acceso a datos de los resultados de evaluacion con camara"""

    def get_registro_de_camara(self, sesion_camara):
        return _primera(self._tabla("Registros").select("*").eq("sesion_camara", sesion_camara).limit(1).execute())

    def guardar_registro_de_camara(self, datos):
        """Inserta una sesion de camara; ``(fila, creado)``. Idempotente por ``sesion_camara``.

        La comprobacion previa evita el error en el caso normal; el indice unico de la base
        es la garantia real cuando dos guardados llegan a la vez (finalizar + desconexion)."""
        existente = self.get_registro_de_camara(datos["sesion_camara"])
        if existente:
            return existente, False
        try:
            fila = _primera(self._tabla("Registros").insert(_solo_permitidos(datos, CAMPOS_REGISTRO)).execute())
        except Exception as error:
            texto = str(error).lower()
            if "23505" in texto or "duplicate key" in texto:
                return self.get_registro_de_camara(datos["sesion_camara"]), False
            if ("23503" in texto or "foreign key" in texto) and any(datos.get(c) for c in VINCULOS_DE_CAPSULA):
                # El profesional quitó la cápsula (o su asignación) mientras la persona hacía el ejercicio: lo que hizo es real y se
                # guarda igual, sin esos vínculos (es lo mismo que deja la base con «on delete set null» al quitarla después).
                # Antes esto daba un error 500 y la serie se perdía.
                # Primero solo la asignación (lo que más se quita); si sigue fallando, la cápsula o su ejercicio también se fueron: todos los vínculos.
                soltar = ("fk_id_asignacion",) if datos.get("fk_id_asignacion") else VINCULOS_DE_CAPSULA
                return self.guardar_registro_de_camara({**datos, **{c: None for c in soltar}})
            raise
        return fila, True

    def listar_registros_de(self, id_paciente, offset=0, limite=10):
        """Resultados de evaluacion del paciente, del mas reciente al mas antiguo; ``(filas, total)``.

        El ejercicio se resuelve con una union (``Ejercicios(...)``): una consulta para toda la pagina,
        no una por fila."""
        respuesta = (self._tabla("Registros").select("*, Ejercicios(nombre, tipo, unidad_dosis)", count="exact")
                     .eq("fk_id_paciente", id_paciente)
                     .order("finalizado_en", desc=True).order("id", desc=True)
                     .range(offset, offset + limite - 1).execute())
        return _filas(respuesta), getattr(respuesta, "count", None) or 0

    def get_registro_anterior(self, id_paciente, id_ejercicio, medicion, antes_de):
        """La serie mas reciente de ese ejercicio y esa forma de medir, anterior al instante ISO ``antes_de``."""
        consulta = (self._tabla("Registros").select("*").eq("fk_id_paciente", id_paciente)
                    .eq("fk_id_ejercicio", id_ejercicio).lt("finalizado_en", antes_de))
        if medicion == "camara":
            consulta = consulta.or_("medicion.eq.camara,medicion.is.null")      # lo anterior a las capsulas no traia la columna
        else:
            consulta = consulta.eq("medicion", medicion)
        return _primera(consulta.order("finalizado_en", desc=True).limit(1).execute())

    def listar_registros_para_evolucion(self, id_paciente, limite=2000):
        """Todas las series medidas del paciente, de la mas antigua a la mas reciente, con el nombre del ejercicio (HU-23)."""
        return _todas(lambda: self._tabla("Registros").select("*, Ejercicios(nombre, tipo, unidad_dosis)")
                      .eq("fk_id_paciente", id_paciente).order("finalizado_en").order("id"), limite)

    def listar_registros_recientes_de(self, ids_pacientes, desde, limite=20000):
        """Series de varios pacientes desde el instante ISO ``desde`` (incluido), de la mas antigua a la mas reciente: lo que
        necesita el panel del kinesiologo para ver a todos sus pacientes con pocas consultas, no una por persona."""
        if not ids_pacientes:
            return []
        return _todas(lambda: self._tabla("Registros").select("*, Ejercicios(nombre, tipo, unidad_dosis)")
                      .in_("fk_id_paciente", [int(i) for i in ids_pacientes]).gte("finalizado_en", desde)
                      .order("finalizado_en").order("id"), limite)

    def listar_instantes_de_actividad(self, id_paciente, desde, hasta, limite=5000):
        """Instantes ISO en que el paciente guardo una serie entre ``desde`` (incluido) y ``hasta`` (excluido); solo la fecha,
        sin ninguna medida (HU-24: de ahi salen los dias con actividad)."""
        filas = _filas(self._tabla("Registros").select("finalizado_en, iniciado_en").eq("fk_id_paciente", id_paciente)
                       .gte("finalizado_en", desde).lt("finalizado_en", hasta).limit(limite).execute())
        return [f.get("finalizado_en") or f.get("iniciado_en") for f in filas]

    def ultima_actividad_de(self, ids_pacientes):
        """``{id_paciente: instante ISO}`` de la ultima serie guardada de cada uno (HU-24); sin series, no aparece."""
        if not ids_pacientes:
            return {}
        respuesta = self.cliente.rpc("ultima_actividad_de", {"p_ids": [int(i) for i in ids_pacientes]}).execute()
        return {f["fk_id_paciente"]: f["ultima"] for f in _filas(respuesta)}

    def listar_registros_previos(self, id_paciente, ids_ejercicio, antes_de, limite=300):
        """Series de esos ejercicios anteriores al instante ISO ``antes_de`` (para comparar con la vez pasada)."""
        if not ids_ejercicio:
            return []
        return _filas(self._tabla("Registros").select("*").eq("fk_id_paciente", id_paciente)
                      .in_("fk_id_ejercicio", list(ids_ejercicio)).lt("finalizado_en", antes_de)
                      .order("finalizado_en", desc=True).limit(limite).execute())

    def listar_registros_de_capsula_entre(self, id_paciente, id_capsula, desde, hasta):
        """Series guardadas de una capsula entre dos instantes ISO (``hasta`` excluido); sirve para saber que hizo hoy."""
        return _filas(self._tabla("Registros").select("*").eq("fk_id_paciente", id_paciente)
                      .eq("fk_id_capsula", id_capsula).gte("finalizado_en", desde).lt("finalizado_en", hasta).execute())
