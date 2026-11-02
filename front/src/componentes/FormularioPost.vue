<!-- <form method="post"> con el token CSRF ya puesto (el servidor lo entrega en lo global de la página). Los atributos pasan al <form>. -->
<script setup>
import { inject } from "vue";

defineProps({ action: { type: String, default: "" }, metodo: { type: String, default: "post" } });
const pagina = inject("pagina");
</script>

<template>
  <form :method="metodo" :action="action">
    <input type="hidden" name="csrf_token" :value="pagina.csrf">
    <slot />
  </form>
</template>
