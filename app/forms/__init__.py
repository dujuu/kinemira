"""Formularios (WTForms) y utilidades para adaptarlos a las plantillas.

Se usa ``wtforms.Form`` (no ``FlaskForm``) porque la proteccion CSRF ya es global
(``CSRFProtect``). Los nombres de campo coinciden con los ``name`` de los
``<input>`` de las plantillas, que reciben ``valores`` y ``errores`` como dicts.
"""

import re

from wtforms import BooleanField, FloatField, Form, IntegerField  # noqa: F401  (Form se reexporta)


# Caracteres de control (salvo tabulador y salto de linea): el NUL hace fallar a la base («\u0000 cannot be converted to text») y
# no tiene sentido en ningun campo de texto.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def limpiar(valor):
    """strip() tolerante a None, sin caracteres de control; para usar como filtro de campo."""
    return _CONTROL.sub("", valor).strip() if isinstance(valor, str) else valor


def en_minusculas(valor):
    return limpiar(valor).lower() if isinstance(valor, str) else valor


def valores(form):
    """Lo que el usuario escribio, por campo (para repoblar el formulario)."""
    return {campo.name: ("y" if campo.data else "") if isinstance(campo, CasillaEstricta)
            else campo.raw_data[0] if campo.raw_data else (campo.data or "")
            for campo in form}


def errores(form):
    """Primer mensaje de error por campo."""
    return {nombre: mensajes[0] for nombre, mensajes in form.errors.items() if mensajes}


class CasillaEstricta(BooleanField):
    """Casilla que falla cerrado: solo ``y``, ``on``, ``true`` o ``1`` (sin distinguir mayusculas) la marcan; cualquier otra cosa, y la
    ausencia, es «no». Es la de un consentimiento: WTForms solo toma como desmarcada ``false`` y el vacio, y ``0``, ``off`` o ``no``
    de un cliente que no es un navegador la marcarian. Si llega mas de un valor, todos deben afirmar."""

    VERDADEROS = ("y", "on", "true", "1")

    def process_formdata(self, valuelist):
        self.data = bool(valuelist) and all(isinstance(v, str) and v.lower() in self.VERDADEROS for v in valuelist)


class NumeroField(FloatField):
    """FloatField que acepta coma decimal y da un mensaje propio si no es un numero."""

    def __init__(self, label=None, validators=None, msg_invalido="Ingresa un número válido.", **kwargs):
        super().__init__(label, validators, **kwargs)
        self.msg_invalido = msg_invalido

    def process_formdata(self, valuelist):
        try:
            super().process_formdata([v.strip().replace(",", ".") for v in valuelist])
        except ValueError:
            self.data = None
            raise ValueError(self.msg_invalido) from None


LIMITE_ENTERO = 10 ** 15      # lo que cabe sin perder exactitud al compararse como decimal; ningun dato de la aplicacion se acerca


class EnteroField(IntegerField):
    """IntegerField con un mensaje propio si no es un numero entero."""

    def __init__(self, label=None, validators=None, msg_invalido="Ingresa un número entero.", **kwargs):
        super().__init__(label, validators, **kwargs)
        self.msg_invalido = msg_invalido

    def process_formdata(self, valuelist):
        try:
            super().process_formdata([v.strip() for v in valuelist])
            if self.data is not None and abs(self.data) > LIMITE_ENTERO:
                raise ValueError        # un numero de cientos de cifras hacia fallar (500) al compararlo con el rango
        except ValueError:
            self.data = None
            raise ValueError(self.msg_invalido) from None
