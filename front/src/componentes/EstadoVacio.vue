<!--
  Estado vacío centrado: icono, título, texto y hasta dos acciones. Reemplaza al macro components/empty_state.html.
  accion / accionSecundaria: {etiqueta, url} (enlace GET) o {etiqueta, formAction} (botón que envía un POST con CSRF); estilo 'primary' | 'secondary'.
-->
<script setup>
import FormularioPost from "./FormularioPost.vue";

defineProps({
  icono: { type: String, required: true },
  titulo: { type: String, required: true },
  texto: { type: String, default: null },
  accion: { type: Object, default: null },
  accionSecundaria: { type: Object, default: null },
  nivel: { type: Number, default: 2 },
  anunciar: { type: Boolean, default: false },
});

function clase(a, defecto) {
  return (a.estilo || defecto) === "primary" ? "btn btn-primary" : "btn btn-outline-secondary";
}
</script>

<template>
  <div class="gt-empty" :role="anunciar ? 'status' : undefined">
    <span class="gt-empty__icon"><i :class="icono" aria-hidden="true"></i></span>
    <component :is="`h${nivel}`" class="gt-empty__title">{{ titulo }}</component>
    <p v-if="texto" class="gt-empty__text">{{ texto }}</p>
    <div v-if="accion || accionSecundaria" class="gt-empty__actions">
      <template v-for="(a, i) in [accion, accionSecundaria]" :key="i">
        <template v-if="a">
          <FormularioPost v-if="a.formAction" :action="a.formAction"><button type="submit" :class="clase(a, i === 0 ? 'primary' : 'secondary')">{{ a.etiqueta }}</button></FormularioPost>
          <a v-else :class="clase(a, i === 0 ? 'primary' : 'secondary')" :href="a.url">{{ a.etiqueta }}</a>
        </template>
      </template>
    </div>
  </div>
</template>
