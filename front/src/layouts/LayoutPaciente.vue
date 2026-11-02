<!--
  Layout de las pantallas de la persona mayor (HU-16; reemplaza a layouts/paciente.html): sin barra de navegación, sin Bootstrap,
  solo tokens.css (--px-*), paciente-app.css y los iconos de Font Awesome. Los avisos se muestran grandes y en lenguaje simple;
  nunca códigos de error. `cabecera=false` cuando la pantalla trae la suya (la del ejercicio, con «Ejercicio N de M»).
-->
<script setup>
import { inject } from "vue";

defineProps({ cabecera: { type: Boolean, default: true } });
const pagina = inject("pagina");
const clase = (c) => `px-mensaje px-mensaje--${c === "success" ? "exito" : (c === "danger" || c === "error" ? "error" : "aviso")}`;
</script>

<template>
  <main id="contenido" class="px-main" tabindex="-1">
    <header v-if="cabecera" class="px-cabecera">
      <span class="px-marca"><span class="px-marca__sello" aria-hidden="true"></span>{{ pagina.brand.nombre }}</span>
    </header>
    <div v-if="pagina.avisos.length" role="status" aria-live="polite">
      <p v-for="(a, i) in pagina.avisos" :key="i" :class="clase(a.categoria)">{{ a.texto }}</p>
    </div>
    <slot />
  </main>
</template>
