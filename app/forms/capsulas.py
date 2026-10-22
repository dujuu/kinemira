from wtforms import FieldList, Form, FormField, SelectField, StringField, TextAreaField
from wtforms.validators import AnyOf, DataRequired, InputRequired, Length, NumberRange, Optional, Regexp, ValidationError

from app.constants import (APOYOS, CANTIDAD_RANGO, DESCANSO_RANGO, FRECUENCIA_RANGO, MAX_EJERCICIOS_CAPSULA,
                           NIVELES_OTAGO, OBJETIVOS_CAPSULA, SERIES_RANGO, TOBILLERA_RANGO)
from app.forms import EnteroField, NumeroField, limpiar

_MSG_SERIES = f"Las series deben estar entre {SERIES_RANGO[0]} y {SERIES_RANGO[1]}."
_MSG_CANTIDAD = f"La cantidad debe estar entre {CANTIDAD_RANGO[0]} y {CANTIDAD_RANGO[1]}."
_MSG_DESCANSO = f"El descanso debe estar entre {DESCANSO_RANGO[0]} y {DESCANSO_RANGO[1]} segundos."
_MSG_TOBILLERA = f"La pesa debe estar entre {TOBILLERA_RANGO[0]} y {TOBILLERA_RANGO[1]} kg."


class ItemCapsulaForm(Form):
    """Un ejercicio de la capsula con su dosis (la existencia del ejercicio se valida contra el catalogo)."""

    fkIdEjercicio = StringField(filters=[limpiar], validators=[
        Regexp(r"^[1-9]\d{0,17}$", message="Selecciona un ejercicio."),
    ])
    series = EnteroField(msg_invalido=_MSG_SERIES, validators=[
        DataRequired(message=_MSG_SERIES), NumberRange(*SERIES_RANGO, message=_MSG_SERIES)])
    cantidad = EnteroField(msg_invalido=_MSG_CANTIDAD, validators=[
        DataRequired(message=_MSG_CANTIDAD), NumberRange(*CANTIDAD_RANGO, message=_MSG_CANTIDAD)])
    descanso = EnteroField(msg_invalido=_MSG_DESCANSO, validators=[
        Optional(), NumberRange(*DESCANSO_RANGO, message=_MSG_DESCANSO)])
    nivel = StringField(filters=[limpiar], validators=[
        Optional(), AnyOf(NIVELES_OTAGO, message="Elige un nivel de la lista.")])
    apoyo = StringField(filters=[limpiar], validators=[
        Optional(), AnyOf([clave for clave, _ in APOYOS], message="Elige un apoyo de la lista.")])
    tobillera = NumeroField(msg_invalido=_MSG_TOBILLERA, validators=[
        Optional(), NumberRange(*TOBILLERA_RANGO, message=_MSG_TOBILLERA)])

    def datos(self):
        """Elemento del arreglo JSON que recibe la funcion SQL ``guardar_capsula``."""
        return {
            "fk_id_ejercicio": int(self.fkIdEjercicio.data), "series": self.series.data, "cantidad": self.cantidad.data,
            "descanso_seg": self.descanso.data if self.descanso.data is not None else 0,
            "nivel": self.nivel.data or None, "apoyo": self.apoyo.data or None,
            "tobillera_kg": self.tobillera.data,
        }


class CapsulaForm(Form):
    nombre = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa el nombre de la cápsula."),
        Length(max=100, message="El nombre no puede superar los 100 caracteres."),
    ])
    objetivo = SelectField(filters=[limpiar], choices=OBJETIVOS_CAPSULA, validate_choice=False, validators=[
        AnyOf([clave for clave, _ in OBJETIVOS_CAPSULA], message="Selecciona un objetivo."),
    ])
    notas = TextAreaField(filters=[limpiar], validators=[
        Length(max=500, message="Las notas no pueden superar los 500 caracteres."),
    ])
    items = FieldList(FormField(ItemCapsulaForm), max_entries=MAX_EJERCICIOS_CAPSULA)

    def validate_items(self, campo):
        if not campo.entries:
            raise ValidationError("Agrega al menos un ejercicio a la cápsula.")

    def datos(self):
        return {"nombre": self.nombre.data, "objetivo": self.objetivo.data, "notas": self.notas.data or "",
                "items": [e.form.datos() for e in self.items.entries]}


def valores_items(form):
    """Lo que se escribio en cada fila (texto crudo), para volver a pintarla sin perder nada."""
    campos = ("fkIdEjercicio", "series", "cantidad", "descanso", "nivel", "apoyo", "tobillera")
    filas = []
    for entrada in form.items.entries:
        fila = {}
        for nombre in campos:
            campo = getattr(entrada.form, nombre)
            fila[nombre] = campo.raw_data[0] if campo.raw_data else ""
        filas.append(fila)
    return filas


def errores_items(form):
    """Primer mensaje de error por campo en cada fila: ``[{campo: mensaje}, ...]``."""
    return [{n: m[0] for n, m in entrada.form.errors.items() if m} for entrada in form.items.entries]


class AsignacionForm(Form):
    fkIdCapsula = StringField(filters=[limpiar], validators=[
        Regexp(r"^[1-9]\d{0,17}$", message="Selecciona una cápsula."),
    ])
    fechaInicio = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa la fecha de inicio."),
        Regexp(r"^\d{4}-\d{2}-\d{2}$", message="Ingresa una fecha válida."),
    ])
    fechaTermino = StringField(filters=[limpiar], validators=[
        DataRequired(message="Ingresa la fecha de término."),
        Regexp(r"^\d{4}-\d{2}-\d{2}$", message="Ingresa una fecha válida."),
    ])
    frecuenciaSemanal = EnteroField(msg_invalido="La frecuencia debe estar entre 1 y 7 veces por semana.", validators=[
        InputRequired(message="Ingresa cuántas veces por semana."),
        NumberRange(*FRECUENCIA_RANGO, message="La frecuencia debe estar entre 1 y 7 veces por semana."),
    ])
