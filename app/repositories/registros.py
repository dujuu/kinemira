"""Acceso a datos de los resultados de evaluacion con camara."""

from app.repositories.base import _filas, _primera, _solo_permitidos

CAMPOS_REGISTRO = (
    "fk_id_paciente", "fk_id_rutina", "fk_id_ejercicio", "fk_id_sesion", "sesion_camara", "iniciado_en",
    "finalizado_en", "motivo_fin", "repeticiones", "duracion", "repeticiones_incompletas", "movimientos_bruscos",
    "alertas_asimetria", "rango_medio", "asimetria_maxima", "detalle",
)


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
            if "23505" in str(error) or "duplicate key" in str(error).lower():
                return self.get_registro_de_camara(datos["sesion_camara"]), False
            raise
        return fila, True

    def listar_registros_de(self, id_paciente, offset=0, limite=10):
        """Resultados de evaluacion del paciente, del mas reciente al mas antiguo; ``(filas, total)``.

        El ejercicio se resuelve con una union (``Ejercicios(...)``): una consulta para toda la pagina,
        no una por fila."""
        respuesta = (self._tabla("Registros").select("*, Ejercicios(nombre, tipo)", count="exact")
                     .eq("fk_id_paciente", id_paciente)
                     .order("finalizado_en", desc=True).order("id", desc=True)
                     .range(offset, offset + limite - 1).execute())
        return _filas(respuesta), getattr(respuesta, "count", None) or 0
