<!--
  «Anular» una observación o una evaluación que quedó en la ficha equivocada: se abre, pide el motivo y lo envía. No borra nada: lo anulado
  sigue a la vista, tachado, con quién y por qué (AvisoAnulada.vue).
-->
<script setup>
import { inject } from "vue";

defineProps({
  accion: { type: String, required: true },
  id: { type: String, required: true },
  que: { type: String, required: true },            // «observación» | «evaluación»
  descripcion: { type: String, required: true },    // para quien usa lector de pantalla: cuál de todas
  pagina_actual: { type: Number, default: null },
});
const pagina = inject("pagina");
</script>

<template>
  <details class="gt-anular">
    <summary>Anular<span class="visually-hidden"> {{ descripcion }}</span></summary>
    <form method="post" :action="accion" class="mt-2">
      <input type="hidden" name="csrf_token" :value="pagina.csrf">
      <input v-if="pagina_actual" type="hidden" name="pagina" :value="pagina_actual">
      <label class="form-label" :for="id">¿Por qué la anulas?</label>
      <input class="form-control" type="text" name="motivo" :id="id" maxlength="200" required autocomplete="off" placeholder="Ejemplo: era de otro paciente">
      <p class="gt-text-muted mt-2 mb-2">No se borra: queda tachada con este motivo y deja de contar. No se puede deshacer.</p>
      <button type="submit" class="btn btn-outline-danger" data-loading-text="Anulando...">Anular {{ que }}</button>
    </form>
  </details>
</template>
