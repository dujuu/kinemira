<!--
  Formulario de ejercicio (alta y edición; reemplaza a views/admin/CRUDejercicios/_formEjercicio.html). El autor no es un campo: siempre es
  el usuario en sesión (y no cambia al editar). `unaColumna` apila todos los campos, para columnas angostas.
-->
<script setup>
import { computed, inject } from "vue";
import CampoForm from "./CampoForm.vue";

const props = defineProps({
  accion: { type: String, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  opciones_categoria: { type: Array, default: () => [] },
  opciones_unidad: { type: Array, default: () => [] },
  opciones_evaluacion: { type: Array, default: () => [] },
  enviar: { type: String, required: true },
  urlCancelar: { type: String, default: null },
  unaColumna: { type: Boolean, default: false },
});
const pagina = inject("pagina");
const col = computed(() => (props.unaColumna ? "col-12" : "col-12 col-md-6"));
const hayErrores = computed(() => Object.keys(props.errores || {}).length > 0);
</script>

<template>
  <form method="post" :action="accion">
    <input type="hidden" name="csrf_token" :value="pagina.csrf">
    <p class="gt-form-legend">Los campos con * son obligatorios.</p>
    <CampoForm nombre="nombre" etiqueta="Nombre del ejercicio" :valor="valores.nombre" :error="errores.nombre" requerido autocomplete="off" :maxlength="100"
               :autofocus="!hayErrores" />
    <CampoForm nombre="tipo" etiqueta="Categoría" tipo="select" :valor="valores.tipo" :error="errores.tipo" requerido :opciones="opciones_categoria"
               placeholder="Selecciona…" ayuda="Bloque del Programa de Ejercicios de Otago al que pertenece." />
    <CampoForm nombre="descripcion" etiqueta="Instrucciones" tipo="textarea" :valor="valores.descripcion" :error="errores.descripcion" requerido :rows="5"
               :maxlength="2000" ayuda="Un paso por línea, en lenguaje simple: es lo que leerá la persona mayor." />
    <div class="row g-3">
      <div :class="col"><CampoForm nombre="unidadDosis" etiqueta="Se mide en" tipo="select" :valor="valores.unidadDosis" :error="errores.unidadDosis" :opciones="opciones_unidad" /></div>
      <div :class="col">
        <CampoForm nombre="cantidadBase" etiqueta="Cantidad habitual" :valor="valores.cantidadBase" :error="errores.cantidadBase" inputmode="numeric" autocomplete="off"
                   :maxlength="3" ayuda="Opcional. Es la dosis que se propone al agregarlo a una cápsula." />
      </div>
    </div>
    <div class="gt-field">
      <div class="form-check">
        <input class="form-check-input" type="checkbox" id="porLado" name="porLado" value="y" :checked="Boolean(valores.porLado)">
        <label class="form-check-label" for="porLado">Se hace por cada lado (pierna o brazo)</label>
      </div>
      <div class="form-check">
        <input class="form-check-input" type="checkbox" id="usaTobillera" name="usaTobillera" value="y" :checked="Boolean(valores.usaTobillera)">
        <label class="form-check-label" for="usaTobillera">Se hace con pesa de tobillo</label>
      </div>
    </div>
    <div class="row g-3">
      <div :class="col"><CampoForm nombre="grupoMuscular" etiqueta="Grupo muscular" :valor="valores.grupoMuscular" :error="errores.grupoMuscular" autocomplete="off" :maxlength="100" /></div>
      <div :class="col"><CampoForm nombre="equipamiento" etiqueta="Equipamiento" :valor="valores.equipamiento" :error="errores.equipamiento" autocomplete="off" :maxlength="100" /></div>
    </div>
    <CampoForm nombre="tipoEvaluacion" etiqueta="Evaluación con cámara" tipo="select" :valor="valores.tipoEvaluacion" :error="errores.tipoEvaluacion"
               :opciones="opciones_evaluacion"
               ayuda="Movimiento del motor de visión con el que se mide este ejercicio. Sin él, se puede asignar a una rutina pero no evaluar." />
    <CampoForm nombre="linkVideo" etiqueta="Enlace al video de referencia" :valor="valores.linkVideo" :error="errores.linkVideo" inputmode="url" autocomplete="off"
               :maxlength="500" :atributos="{ autocapitalize: 'none', spellcheck: 'false' }" />
    <div class="gt-actions-row">
      <button type="submit" class="btn btn-primary" data-loading-text="Guardando...">{{ enviar }}</button>
      <a v-if="urlCancelar" class="btn btn-outline-secondary" :href="urlCancelar">Cancelar</a>
    </div>
  </form>
</template>
