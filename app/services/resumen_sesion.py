"""Resumen acumulado de una sesión de evaluación con cámara (sin Flask ni MediaPipe).

Se alimenta con el ``info`` que ``EjercicioSession.procesar`` ya devuelve en cada
cuadro; no toca ni depende de la lógica de conteo del motor. Las alertas se cuentan
como *episodios* (cada vez que pasan de apagadas a encendidas), no como cuadros, para
que el número no dependa de los fps de la cámara.
"""

from datetime import datetime, timezone

_ASIMETRIAS = ("asimetria_cadera", "asimetria_codo")


def _ahora():
    return datetime.now(timezone.utc)


class ResumenSesion:
    def __init__(self, tipo, ahora=_ahora):
        self.tipo = tipo
        self._ahora = ahora
        self.inicio = ahora()
        self.ultimo_cuadro = None
        self.cuadros = 0
        self.cuadros_con_persona = 0
        self.repeticiones = 0
        self.repeticiones_incompletas = 0
        self.movimientos_bruscos = 0
        self.alertas_asimetria = 0
        self.asimetria_maxima = None
        self.errores_forma = {}        # nombre -> episodios
        self._rangos = []
        self._activas = set()          # alertas encendidas en el cuadro anterior

    def _flanco(self, clave, encendida):
        """True solo cuando ``clave`` pasa de apagada a encendida."""
        if not encendida:
            self._activas.discard(clave)
            return False
        if clave in self._activas:
            return False
        self._activas.add(clave)
        return True

    def registrar(self, info):
        self.cuadros += 1
        self.ultimo_cuadro = self._ahora()
        if info.get("detectado"):
            self.cuadros_con_persona += 1
        cuenta = info.get("count") or 0
        if cuenta > self.repeticiones:
            # Una repeticion acaba de completarse: el motor deja en el mismo info el rango de
            # movimiento y si fue incompleta (son los de ESA repeticion).
            self.repeticiones = cuenta
            if info.get("rango_movimiento") is not None:
                self._rangos.append(info["rango_movimiento"])
            if info.get("repeticion_incompleta"):
                self.repeticiones_incompletas += 1
        if self._flanco("brusco", info.get("movimiento_brusco")):
            self.movimientos_bruscos += 1
        if self._flanco("asimetria", info.get("alerta_asimetria")):
            self.alertas_asimetria += 1
        for clave in _ASIMETRIAS:
            valor = info.get(clave)
            if isinstance(valor, (int, float)) and (self.asimetria_maxima is None or valor > self.asimetria_maxima):
                self.asimetria_maxima = valor
        for error in info.get("errores_forma") or []:
            nombre = error.get("nombre")
            if nombre and self._flanco("forma:" + nombre, error.get("alerta")):
                self.errores_forma[nombre] = self.errores_forma.get(nombre, 0) + 1

    @property
    def tiene_actividad(self):
        """Hubo al menos un cuadro con la persona a la vista (evita guardar sesiones vacías)."""
        return self.cuadros_con_persona > 0

    @property
    def duracion_segundos(self):
        if self.ultimo_cuadro is None:
            return 0.0
        return round(max(0.0, (self.ultimo_cuadro - self.inicio).total_seconds()), 1)

    @property
    def rango_medio(self):
        return round(sum(self._rangos) / len(self._rangos), 1) if self._rangos else None
