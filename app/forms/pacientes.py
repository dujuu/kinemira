from wtforms import Form, SelectField, StringField, TextAreaField
from wtforms.validators import AnyOf, DataRequired, Length, NumberRange, Optional, Regexp, ValidationError

from app.constants import (ANIO_NACIMIENTO_MINIMO, ESTATURA_RANGO, EVALUACIONES, GENEROS, LARGO_NOMBRE,
                           OBJETIVOS_RUTINA, PESO_RANGO)
from app.forms import CasillaEstricta, NumeroField, en_minusculas, limpiar
from app.services import perfil_sensorial
from app.utils import formato

_FECHA_ISO = r"^\d{4}-\d{2}-\d{2}$"
_MSG_PESO = "El peso debe estar entre 20 y 300 kg."
_MSG_ESTATURA = "La estatura debe estar entre 1,00 y 2,20 m."


def _fecha_nacimiento_valida(form, campo):
    fecha = formato.a_fecha(campo.data)
    if fecha is None or fecha.year < ANIO_NACIMIENTO_MINIMO:
        raise ValidationError("Ingresa una fecha de nacimiento válida.")
    if fecha > formato.hoy():
        raise ValidationError("La fecha de nacimiento no puede ser futura.")


def _limitacion_del_catalogo(form, campo):
    if campo.data not in {str(valor) for valor, _ in campo.choices}:
        raise ValidationError("Selecciona una limitación de la lista.")


def _normal_si_falta(valor):
    """Un formulario sin estos campos (uno antiguo, o una prueba) vale como «sin dificultad»: lo no dicho no es una limitación."""
    return valor or "normal"


def _fecha_valida(form, campo):
    if formato.a_fecha(campo.data) is None:
        raise ValidationError("Ingresa una fecha válida.")


class PacienteForm(Form):
    nombrePaciente = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el nombre del paciente."),
        Length(max=LARGO_NOMBRE, message=f"El nombre no puede superar los {LARGO_NOMBRE} caracteres."),
    ])
    fechaNacimiento = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa la fecha de nacimiento."),
        Regexp(_FECHA_ISO, message="Ingresa una fecha de nacimiento válida."),
        _fecha_nacimiento_valida,
    ])
    genero = StringField(filters=[en_minusculas], validators=[
        AnyOf([valor for valor, _ in GENEROS], message="Selecciona el género."),
    ])
    # Las opciones salen del catalogo de la base: las fija ``con_limitaciones`` antes de validar.
    fkIdLimitacion = SelectField(filters=[limpiar], choices=[], validate_choice=False, validators=[
        DataRequired(message="Selecciona la limitación física (elige «Ninguna» si no tiene)."),
        _limitacion_del_catalogo,
    ])
    # Perfil sensorial: decide que ayudas se encienden en la pantalla de la persona (ver services/perfil_sensorial.py).
    vision = StringField(filters=[en_minusculas, _normal_si_falta], validators=[
        AnyOf(perfil_sensorial.NIVELES, message="Selecciona cuánto ve la persona."),
    ])
    audicion = StringField(filters=[en_minusculas, _normal_si_falta], validators=[
        AnyOf(perfil_sensorial.NIVELES, message="Selecciona cuánto oye la persona."),
    ])
    peso = NumeroField(msg_invalido=_MSG_PESO, validators=[
        Optional(), NumberRange(*PESO_RANGO, message=_MSG_PESO),
    ])
    estatura = NumeroField(msg_invalido=_MSG_ESTATURA, validators=[
        Optional(), NumberRange(*ESTATURA_RANGO, message=_MSG_ESTATURA),
    ])
    # «Autoriza que se grabe video de sus ejercicios»: solo y/on/true/1 autorizan; desmarcada, ausente o cualquier otro valor es «no».
    # NO va en ``datos()``: desde cuándo autoriza depende de cómo estaba antes, y eso lo resuelve ``services/grabaciones.autorizacion``.
    autorizaVideo = CasillaEstricta()

    @classmethod
    def con_limitaciones(cls, formdata, limitaciones):
        """Formulario con las limitaciones vigentes del catalogo como opciones validas."""
        form = cls(formdata)
        form.fkIdLimitacion.choices = [(str(lim["id"]), lim["nombre"]) for lim in limitaciones]
        return form

    def autoriza_video(self):
        """Lo que dice la casilla de video (solo valida si ``validate()`` fue True)."""
        return bool(self.autorizaVideo.data)

    def datos(self):
        """Fila lista para el repositorio (solo valida si ``validate()`` fue True)."""
        fecha = formato.a_fecha(self.fechaNacimiento.data)
        return {
            "nombre_completo": self.nombrePaciente.data,
            "fecha_nacimiento": fecha.isoformat() if fecha else None,
            "genero": self.genero.data,
            "peso": self.peso.data,
            "estatura": self.estatura.data,
            "fk_id_limitacion": int(self.fkIdLimitacion.data),
            "vision": self.vision.data,
            "audicion": self.audicion.data,
        }


class SesionForm(Form):
    fecha = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa la fecha de la sesión."),
        Regexp(_FECHA_ISO, message="Ingresa una fecha válida."),
        _fecha_valida,
    ])
    objetivo = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el objetivo de la sesión."),
        Length(max=200, message="El objetivo no puede superar los 200 caracteres."),
    ])
    evaluacion = StringField(filters=[limpiar], validators=[
        AnyOf(EVALUACIONES, message="Selecciona una evaluación."),
    ])
    comentarios = TextAreaField(filters=[limpiar], validators=[
        Length(max=1000, message="Los comentarios no pueden superar los 1000 caracteres."),
    ])

    def datos(self):
        return {"fecha": self.fecha.data, "objetivo": self.objetivo.data,
                "evaluacion": self.evaluacion.data, "comentarios": self.comentarios.data or ""}


class RutinaForm(Form):
    tituloRutina = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el título de la rutina."),
        Length(max=100, message="El título no puede superar los 100 caracteres."),
    ])
    objetivoRutina = StringField(filters=[limpiar], validators=[
        AnyOf([valor for valor, _ in OBJETIVOS_RUTINA], message="Selecciona un objetivo."),
    ])
    tiempoRutina = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa la duración en minutos."),
        Regexp(r"^\d+$", message="La duración debe estar entre 5 y 300 minutos."),
    ])
    notasRutina = TextAreaField(filters=[limpiar], validators=[
        Length(max=500, message="Las notas no pueden superar los 500 caracteres."),
    ])

    def validate_tiempoRutina(self, campo):
        if campo.data and campo.data.isdigit() and not 5 <= int(campo.data) <= 300:
            raise ValidationError("La duración debe estar entre 5 y 300 minutos.")

    def datos(self):
        return {"titulo": self.tituloRutina.data, "objetivo": self.objetivoRutina.data,
                "duracion": int(self.tiempoRutina.data), "notas": self.notasRutina.data or ""}
