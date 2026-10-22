"""Registro de eventos con niveles (sin ``print``): formato unico y nivel configurable."""

import logging

FORMATO = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configurar_logs(nivel="INFO"):
    """Deja los registros de la app (auditoria, evaluacion...) visibles en consola.

    Solo toca los loggers propios; los de Werkzeug/gunicorn conservan su configuracion."""
    nivel = getattr(logging, str(nivel).upper(), logging.INFO)
    manejador = logging.StreamHandler()
    manejador.setFormatter(logging.Formatter(FORMATO))
    for nombre in ("auditoria", "evaluacion"):
        registro = logging.getLogger(nombre)
        registro.setLevel(nivel)
        if not any(getattr(h, "_adult_trainer", False) for h in registro.handlers):
            manejador._adult_trainer = True
            registro.addHandler(manejador)
