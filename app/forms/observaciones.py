from wtforms import Form, TextAreaField
from wtforms.validators import DataRequired, Length

from app.forms import limpiar


class ObservacionForm(Form):
    """Una observacion fechada sobre el paciente (la fecha la pone el servidor: hoy)."""

    texto = TextAreaField(filters=[limpiar], validators=[
        DataRequired(message="Escribe la observación."),
        Length(max=1000, message="La observación no puede superar los 1000 caracteres."),
    ])


class AnulacionForm(Form):
    """Por que se anula una observacion o una evaluacion (queda a la vista junto a lo anulado)."""

    motivo = TextAreaField(filters=[limpiar], validators=[
        DataRequired(message="Escribe el motivo de la anulación."),
        Length(max=200, message="El motivo no puede superar los 200 caracteres."),
    ])
