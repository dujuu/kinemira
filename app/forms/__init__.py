"""Formularios (WTForms) y utilidades para adaptarlos a las plantillas.

Se usa ``wtforms.Form`` (no ``FlaskForm``) porque la proteccion CSRF ya es global
(``CSRFProtect``). Los nombres de campo coinciden con los ``name`` de los
``<input>`` de las plantillas, que reciben ``valores`` y ``errores`` como dicts.
"""

from wtforms import FloatField, Form, IntegerField  # noqa: F401  (Form se reexporta)


def limpiar(valor):
    """strip() tolerante a None, para usar como filtro de campo."""
    return valor.strip() if isinstance(valor, str) else valor


def en_minusculas(valor):
    return limpiar(valor).lower() if isinstance(valor, str) else valor


def valores(form):
    """Lo que el usuario escribio, por campo (para repoblar el formulario)."""
    return {campo.name: (campo.raw_data[0] if campo.raw_data else (campo.data or ""))
            for campo in form}


def errores(form):
    """Primer mensaje de error por campo."""
    return {nombre: mensajes[0] for nombre, mensajes in form.errors.items() if mensajes}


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


class EnteroField(IntegerField):
    """IntegerField con un mensaje propio si no es un numero entero."""

    def __init__(self, label=None, validators=None, msg_invalido="Ingresa un número entero.", **kwargs):
        super().__init__(label, validators, **kwargs)
        self.msg_invalido = msg_invalido

    def process_formdata(self, valuelist):
        try:
            super().process_formdata([v.strip() for v in valuelist])
        except ValueError:
            self.data = None
            raise ValueError(self.msg_invalido) from None
