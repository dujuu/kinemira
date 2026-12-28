<!-- Formulario de paciente, alta y edición (reemplaza a views/kine/CRUDpacientes/_formPaciente.html). El kinesiólogo siempre sale de la sesión: no hay campo de dueño. -->
<script setup>
import { inject } from "vue";
import CampoForm from "./CampoForm.vue";

defineProps({
  accion: { type: String, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  generos: { type: Array, default: () => [] },
  limitaciones: { type: Array, default: () => [] },
  visiones: { type: Array, default: () => [] },
  audiciones: { type: Array, default: () => [] },
  hoy: { type: String, default: "" },
  video_dias: { type: Number, default: 14 },
  enviar: { type: String, required: true },
  urlCancelar: { type: String, required: true },
});
const pagina = inject("pagina");
</script>

<template>
  <form method="post" :action="accion">
    <input type="hidden" name="csrf_token" :value="pagina.csrf">
    <!-- Huella de los datos con que se abrió el formulario: si la ficha cambió en otra pestaña, el servidor no la pisa. -->
    <input v-if="valores.version" type="hidden" name="version" :value="valores.version">
    <p class="gt-form-legend">Los campos con * son obligatorios.</p>
    <CampoForm nombre="nombrePaciente" etiqueta="Nombre completo" :valor="valores.nombrePaciente" :error="errores.nombrePaciente" requerido autocomplete="off" :maxlength="100" />
    <CampoForm nombre="fechaNacimiento" etiqueta="Fecha de nacimiento" tipo="date" :valor="valores.fechaNacimiento" :error="errores.fechaNacimiento" requerido :atributos="{ max: hoy }" />
    <CampoForm nombre="genero" etiqueta="Género" tipo="radio-group" :valor="valores.genero" :error="errores.genero" requerido :opciones="generos" />
    <CampoForm nombre="fkIdLimitacion" etiqueta="Limitación física" tipo="select" :valor="valores.fkIdLimitacion" :error="errores.fkIdLimitacion" requerido :opciones="limitaciones"
               placeholder="Selecciona…" ayuda="Elige «Ninguna» si no tiene. El kinesiólogo adapta la rutina a esta limitación." />
    <CampoForm nombre="vision" etiqueta="Visión" tipo="radio-group" :valor="valores.vision || 'normal'" :error="errores.vision" requerido :opciones="visiones"
               ayuda="Si no ve o ve poco, su pantalla se adapta: lee el ejercicio en voz alta, la guía a quedar frente a la cámara y agranda la letra." />
    <CampoForm nombre="audicion" etiqueta="Audición" tipo="radio-group" :valor="valores.audicion || 'normal'" :error="errores.audicion" requerido :opciones="audiciones"
               ayuda="Si no oye o oye poco, su pantalla agranda los avisos escritos y, si no oye, no usa la voz." />
    <CampoForm nombre="peso" etiqueta="Peso (kg)" :valor="valores.peso" :error="errores.peso" inputmode="decimal" autocomplete="off" ayuda="Entre 20 y 300 kg. Puedes usar coma." />
    <CampoForm nombre="estatura" etiqueta="Estatura (m)" :valor="valores.estatura" :error="errores.estatura" inputmode="decimal" autocomplete="off" ayuda="Entre 1,00 y 2,20 m. Puedes usar coma." />
    <div class="gt-field">
      <div class="form-check gt-casilla">
        <input class="form-check-input" type="checkbox" id="autorizaVideo" name="autorizaVideo" value="y" :checked="Boolean(valores.autorizaVideo)" aria-describedby="autorizaVideo-ayuda">
        <label class="form-check-label" for="autorizaVideo">Autoriza que se grabe video de sus ejercicios (se borra a los {{ video_dias }} días)</label>
      </div>
      <p class="gt-field__help" id="autorizaVideo-ayuda">
        Marca esta casilla solo si la persona lo aceptó. Con ella marcada, la cámara también guarda un video de cada ejercicio, sin sonido, y solo tú puedes verlo y descargarlo.
        Si la desmarcas, deja de grabarse, pero no borra los videos ya grabados: desaparecen solos a los {{ video_dias }} días.
      </p>
    </div>
    <div class="gt-actions-row">
      <button type="submit" class="btn btn-primary" data-loading-text="Guardando...">{{ enviar }}</button>
      <a class="btn btn-outline-secondary" :href="urlCancelar">Cancelar</a>
    </div>
  </form>
</template>
