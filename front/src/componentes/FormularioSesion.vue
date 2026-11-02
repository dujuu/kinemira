<!-- Formulario de sesión, alta y edición (reemplaza a views/kine/CRUDsesiones/_formSesion.html). La sesión pertenece siempre al paciente de la URL. -->
<script setup>
import { inject } from "vue";
import CampoForm from "./CampoForm.vue";

defineProps({
  accion: { type: String, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  evaluaciones: { type: Array, default: () => [] },
  enviar: { type: String, required: true },
  urlCancelar: { type: String, default: null },
});
const pagina = inject("pagina");
</script>

<template>
  <form method="post" :action="accion">
    <input type="hidden" name="csrf_token" :value="pagina.csrf">
    <p class="gt-form-legend">Los campos con * son obligatorios.</p>
    <CampoForm nombre="fecha" etiqueta="Fecha" tipo="date" :valor="valores.fecha" :error="errores.fecha" requerido />
    <CampoForm nombre="objetivo" etiqueta="Objetivo" :valor="valores.objetivo" :error="errores.objetivo" requerido :maxlength="200" autocomplete="off" />
    <CampoForm nombre="evaluacion" etiqueta="Evaluación" tipo="select" :valor="valores.evaluacion" :error="errores.evaluacion" requerido placeholder="Selecciona una evaluación" :opciones="evaluaciones" />
    <CampoForm nombre="comentarios" etiqueta="Comentarios" tipo="textarea" :valor="valores.comentarios" :error="errores.comentarios" :maxlength="1000" />
    <div class="gt-actions-row">
      <button type="submit" class="btn btn-primary" data-loading-text="Guardando...">{{ enviar }}</button>
      <a v-if="urlCancelar" class="btn btn-outline-secondary" :href="urlCancelar">Cancelar</a>
    </div>
  </form>
</template>
