"""Tope de cuadros por segundo de cada conexion de camara (HT-09), con la misma biblioteca que usa Flask-Limiter.

El navegador legitimo manda un cuadro y espera su respuesta antes del siguiente (~20 por segundo); quien inunde el canal con
miles de cuadros por segundo gastaria el motor de vision del servidor. Ventana deslizante en memoria, una clave por conexion.
"""

from limits import parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter


class TopeCuadros:
    def __init__(self, limite):
        """``limite`` en el formato de Flask-Limiter, p. ej. ``"60 per second"``."""
        self._limite = parse(limite)
        self._ventana = MovingWindowRateLimiter(MemoryStorage())

    def permitir(self, clave):
        """Cuenta un cuadro de ``clave``; False si ya paso el tope de la ventana."""
        return self._ventana.hit(self._limite, str(clave))

    def olvidar(self, clave):
        self._ventana.clear(self._limite, str(clave))
