<!-- Formulario de rutina, alta y edición (reemplaza a views/kine/CRUDrutinas/_formRutina.html). `carga` es el texto del botón mientras guarda. -->
<script setup>
import { inject } from "vue";
import CampoForm from "./CampoForm.vue";

defineProps({
  accion: { type: String, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  objetivos_rutina: { type: Array, default: () => [] },
  enviar: { type: String, required: true },
  carga: { type: String, required: true },
  urlCancelar: { type: String, default: null },
});
const pagina = inject("pagina");
</script>

<template>
  <form method="post" :action="accion">
    <input type="hidden" name="csrf_token" :value="pagina.csrf">
    <p class="gt-form-legend">Los campos con * son obligatorios.</p>
    <CampoForm nombre="tituloRutina" etiqueta="Título" :valor="valores.tituloRutina" :error="errores.tituloRutina" requerido :maxlength="100" autocomplete="off"
               placeholder="Ejemplo: Rutina de flexibilidad" />
    <CampoForm nombre="objetivoRutina" etiqueta="Objetivo" tipo="select" :valor="valores.objetivoRutina" :error="errores.objetivoRutina" requerido
               placeholder="Selecciona un objetivo" :opciones="objetivos_rutina" />
    <CampoForm nombre="tiempoRutina" etiqueta="Duración (minutos)" tipo="number" :valor="valores.tiempoRutina" :error="errores.tiempoRutina" requerido inputmode="numeric"
               ayuda="Entre 5 y 300 minutos." :atributos="{ min: 5, max: 300, step: 1 }" />
    <CampoForm nombre="notasRutina" etiqueta="Notas" tipo="textarea" :valor="valores.notasRutina" :error="errores.notasRutina" :maxlength="500" />
    <div class="gt-actions-row">
      <button type="submit" class="btn btn-primary" :data-loading-text="carga">{{ enviar }}</button>
      <a v-if="urlCancelar" class="btn btn-outline-secondary" :href="urlCancelar">Cancelar</a>
    </div>
  </form>
</template>
