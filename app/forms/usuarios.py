from wtforms import Form, StringField
from wtforms.validators import AnyOf, DataRequired, Length, Regexp

from app.constants import LARGO_NOMBRE, ROLES
from app.forms import en_minusculas, limpiar

_MSG_LARGO = f"El nombre no puede superar los {LARGO_NOMBRE} caracteres."


class NombreCompletoForm(Form):

    nombre_completo = StringField(
        filters=[limpiar],
        validators=[DataRequired(message="Ingresa el nombre completo."),
                    Length(max=LARGO_NOMBRE, message=_MSG_LARGO)],
    )


class PerfilForm(NombreCompletoForm):
    nombre_completo = StringField(
        filters=[limpiar],
        validators=[DataRequired(message="Ingresa tu nombre completo."),
                    Length(max=LARGO_NOMBRE, message=_MSG_LARGO)],
    )


class UsuarioEditarForm(NombreCompletoForm):
    rol = StringField(filters=[limpiar], validators=[AnyOf(ROLES, message="Elige un rol.")])


class UsuarioNuevoForm(UsuarioEditarForm):
    username = StringField(
        filters=[en_minusculas],
        validators=[
            DataRequired(message="Ingresa el nombre de usuario."),
            Regexp(r"^[a-z0-9._]{3,30}$",
                   message="Usa solo minúsculas, números, punto y guion bajo (entre 3 y 30 caracteres)."),
        ],
    )
