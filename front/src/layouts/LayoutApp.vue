<!--
  Layout del profesional y del administrador (reemplaza a layouts/base.html): enlace «Saltar al contenido», barra de navegación,
  región de avisos, el contenido en <main id="contenido"> y el pie. Con `sinBarra` (login y errores) no se pinta la barra ni el pie.
-->
<script setup>
import { inject, nextTick, onUpdated } from "vue";
import BarraNavegacion from "../componentes/BarraNavegacion.vue";
import PiePagina from "../componentes/PiePagina.vue";
import RegionFlash from "../componentes/RegionFlash.vue";

defineProps({ sinBarra: { type: Boolean, default: false }, sinAvisos: { type: Boolean, default: false } });
const pagina = inject("pagina");
onUpdated(() => nextTick(() => window.GtUi && window.GtUi.init()));
</script>

<template>
  <a class="gt-skip-link" href="#contenido">Saltar al contenido</a>
  <BarraNavegacion v-if="!sinBarra && pagina.usuario" />
  <main id="contenido" class="gt-main" tabindex="-1">
    <div v-if="!sinAvisos" class="gt-page-flash"><RegionFlash :mensajes="pagina.avisos" /></div>
    <slot />
  </main>
  <PiePagina v-if="!sinBarra" />
</template>
