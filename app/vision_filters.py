"""
Suavizado temporal de landmarks con el filtro OneEuro.

APORTE DE VISIÓN COMPUTACIONAL (no heredado del proyecto original de 2023):
los 33 landmarks que entrega MediaPipe tiemblan frame a frame (jitter),
incluso con la persona quieta, porque cada frame se procesa de forma
independiente. Ese ruido se propagaba directo a los ángulos calculados en
app/functions.py y de ahí al conteo de repeticiones, produciendo falsos
positivos/negativos con los umbrales duros ya existentes.

Implementación del filtro OneEuro (Casiez, G., Roussel, N., & Vogel, D.
"1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in
Interactive Systems". CHI 2012). Es un pasa-bajos exponencial cuyo cutoff
se adapta a la velocidad de la señal: cuando el punto se mueve rápido baja
el suavizado (para no introducir retraso perceptible), y cuando está casi
quieto sube el suavizado (para eliminar el jitter). Referencia de la
fórmula: https://cristal.univ-lille.fr/~casiez/1euro/

Se aplica sobre las coordenadas (x, y) de los 33 landmarks, ANTES de que
app/functions.py calcule cualquier ángulo — así toda la lógica heredada
(ley de cosenos, umbrales de conteo, dibujo del esqueleto) hereda el
suavizado sin haber sido modificada.
"""
import math

from mediapipe.tasks.python.components.containers.landmark import NormalizedLandmark

NUM_LANDMARKS = 33


class OneEuroFilter:
    """Filtro escalar OneEuro. Una instancia filtra una sola señal 1D."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev = None
        self._dx_prev = 0.0

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def filter(self, x: float, dt: float) -> float:
        """dt en segundos, transcurridos desde la llamada anterior."""
        if self._x_prev is None:
            self._x_prev = x
            self._dx_prev = 0.0
            return x

        dt = max(dt, 1e-3)

        # Derivada de la señal, suavizada con un cutoff fijo (d_cutoff)
        dx = (x - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self._dx_prev

        # Cutoff adaptativo: más velocidad => menos suavizado (menos lag)
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1 - a) * self._x_prev

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        return x_hat

    def reset(self):
        self._x_prev = None
        self._dx_prev = 0.0


class LandmarkSmoother:
    """Banco de filtros OneEuro para las 33x2 trayectorias (x, y) de una
    persona detectada. Una instancia por EjercicioSession (ver
    app/functions.py), para no mezclar estado entre clientes.
    """

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007,
                 d_cutoff: float = 1.0, reset_gap_ms: float = 500):
        self._min_cutoff = min_cutoff
        self._beta = beta
        self._d_cutoff = d_cutoff
        self._reset_gap_ms = reset_gap_ms
        self._filtros_x = [OneEuroFilter(min_cutoff, beta, d_cutoff) for _ in range(NUM_LANDMARKS)]
        self._filtros_y = [OneEuroFilter(min_cutoff, beta, d_cutoff) for _ in range(NUM_LANDMARKS)]
        self._last_timestamp_ms = None

    def suavizar(self, landmarks, timestamp_ms: float):
        """Devuelve una nueva lista de landmarks con x,y suavizados
        (z y visibility se copian sin filtrar: no son señales de posición
        continua que la app use para nada)."""
        if self._last_timestamp_ms is not None:
            gap_ms = timestamp_ms - self._last_timestamp_ms
            if gap_ms > self._reset_gap_ms:
                # Hueco largo (persona salió de cuadro y volvió, o se
                # atrasó la red): el estado viejo del filtro produciría un
                # "barrido" fantasma desde la posición anterior si no se
                # reinicia.
                self.reset()

        dt = 1.0
        if self._last_timestamp_ms is not None:
            dt = (timestamp_ms - self._last_timestamp_ms) / 1000.0
        self._last_timestamp_ms = timestamp_ms

        salida = []
        for i, lm in enumerate(landmarks):
            x_f = self._filtros_x[i].filter(lm.x, dt)
            y_f = self._filtros_y[i].filter(lm.y, dt)
            salida.append(NormalizedLandmark(
                x=x_f, y=y_f, z=lm.z, visibility=lm.visibility, presence=lm.presence,
            ))
        return salida

    def reset(self):
        for f in self._filtros_x:
            f.reset()
        for f in self._filtros_y:
            f.reset()
        self._last_timestamp_ms = None
