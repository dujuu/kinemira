from wtforms import Form, StringField
from wtforms.validators import AnyOf, Regexp

from app.forms import limpiar


class AgregarEjercicioForm(Form):
    """Ejercicio del catalogo que se agrega a una rutina (la existencia se valida contra la base)."""

    fkIdEjercicio = StringField(filters=[limpiar], validators=[
        Regexp(r"^[1-9]\d{0,17}$", message="Selecciona un ejercicio."),
    ])

    def id_ejercicio(self):
        return int(self.fkIdEjercicio.data)


class MoverEjercicioForm(Form):
    direccion = StringField(filters=[limpiar], validators=[
        AnyOf(("arriba", "abajo"), message="Dirección no válida."),
    ])
