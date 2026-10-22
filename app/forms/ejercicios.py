from wtforms import Form, StringField, TextAreaField
from wtforms.validators import AnyOf, DataRequired, Length, Optional, Regexp

from app.constants import EJERCICIOS_CAMARA
from app.forms import limpiar


class EjercicioForm(Form):
    """Nombres de campo = ``name`` de los inputs de CRUDejercicios (legado)."""

    nombre = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el nombre del ejercicio."),
        Length(max=100, message="El nombre no puede superar los 100 caracteres."),
    ])
    tipo = StringField(filters=[limpiar], validators=[Length(max=60)])
    dificultad = StringField(filters=[limpiar], validators=[Length(max=60)])
    equipamiento = StringField(filters=[limpiar], validators=[Length(max=100)])
    grupoMuscular = StringField(filters=[limpiar], validators=[Length(max=100)])
    descripcion = TextAreaField(filters=[limpiar], validators=[Length(max=1000)])
    linkVideo = StringField(filters=[limpiar], validators=[Length(max=500)])
    # Vacio = la camara aun no evalua este ejercicio.
    tipoEvaluacion = StringField(filters=[limpiar], validators=[
        Optional(),
        AnyOf(["", *[clave for clave, _ in EJERCICIOS_CAMARA]], message="Elige un movimiento de la lista."),
    ])
    fkIdLimitacion = StringField(filters=[limpiar], validators=[
        Optional(), Regexp(r"^[1-9]\d*$", message="Selecciona una limitación válida."),
    ])

    def datos(self):
        return {
            "nombre": self.nombre.data, "tipo": self.tipo.data, "dificultad": self.dificultad.data,
            "equipamiento": self.equipamiento.data, "grupo_muscular": self.grupoMuscular.data,
            "descripcion": self.descripcion.data or "", "link_video": self.linkVideo.data,
            "fk_id_limitacion": self.fkIdLimitacion.data or "1",
            "tipo_evaluacion": self.tipoEvaluacion.data or None,
        }
