from wtforms import Form, TextAreaField
from wtforms.validators import DataRequired, Length

from app.forms import limpiar


class ObservacionForm(Form):
    """Una observacion fechada sobre el paciente (la fecha la pone el servidor: hoy)."""

    texto = TextAreaField(filters=[limpiar], validators=[
        DataRequired(message="Escribe la observación."),
        Length(max=1000, message="La observación no puede superar los 1000 caracteres."),
    ])
