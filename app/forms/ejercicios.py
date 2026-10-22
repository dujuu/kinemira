from wtforms import BooleanField, Form, SelectField, StringField, TextAreaField
from wtforms.validators import AnyOf, DataRequired, Length, Optional, Regexp

from app.constants import CATEGORIAS_EJERCICIO, EJERCICIOS_CAMARA, UNIDADES_DOSIS
from app.forms import limpiar


class EjercicioForm(Form):
    """Nombres de campo = ``name`` de los inputs de CRUDejercicios (legado)."""

    nombre = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el nombre del ejercicio."),
        Length(max=100, message="El nombre no puede superar los 100 caracteres."),
    ])
    # Categoria del programa (bloque de Otago): obligatoria.
    tipo = SelectField(filters=[limpiar], choices=CATEGORIAS_EJERCICIO, validate_choice=False, validators=[
        DataRequired(message="Elige la categoría del ejercicio."),
        AnyOf([clave for clave, _ in CATEGORIAS_EJERCICIO], message="Elige una categoría de la lista."),
    ])
    # Instrucciones de ejecucion: obligatorias (el kinesiologo y la persona mayor las leen).
    descripcion = TextAreaField(filters=[limpiar], validators=[
        DataRequired(message="Escribe las instrucciones del ejercicio."),
        Length(max=2000, message="Las instrucciones no pueden superar los 2000 caracteres."),
    ])
    unidadDosis = SelectField(filters=[limpiar], choices=UNIDADES_DOSIS, validate_choice=False, default="repeticiones",
                              validators=[AnyOf([clave for clave, _ in UNIDADES_DOSIS], message="Elige una unidad de la lista.")])
    cantidadBase = StringField(filters=[limpiar], validators=[
        Optional(), Regexp(r"^[1-9]\d{0,2}$", message="La cantidad debe ser un número entre 1 y 999."),
    ])
    porLado = BooleanField()
    usaTobillera = BooleanField()
    equipamiento = StringField(filters=[limpiar], validators=[Length(max=100)])
    grupoMuscular = StringField(filters=[limpiar], validators=[Length(max=100)])
    linkVideo = StringField(filters=[limpiar], validators=[Length(max=500)])
    # Vacio = la camara aun no evalua este ejercicio (queda marcado como no evaluable).
    tipoEvaluacion = StringField(filters=[limpiar], validators=[
        Optional(),
        AnyOf(["", *[clave for clave, _ in EJERCICIOS_CAMARA]], message="Elige un movimiento de la lista."),
    ])

    def datos(self):
        return {
            "nombre": self.nombre.data, "tipo": self.tipo.data, "descripcion": self.descripcion.data,
            "unidad_dosis": self.unidadDosis.data or "repeticiones",
            "cantidad_base": int(self.cantidadBase.data) if self.cantidadBase.data else None,
            "por_lado": bool(self.porLado.data), "usa_tobillera": bool(self.usaTobillera.data),
            "equipamiento": self.equipamiento.data, "grupo_muscular": self.grupoMuscular.data,
            "link_video": self.linkVideo.data, "tipo_evaluacion": self.tipoEvaluacion.data or None,
        }
