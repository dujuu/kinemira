<!-- Páginas de error 400, 403, 404, 405, 410, 429, 500 y 503 (reemplaza a views/otros/<código>.html). No consulta nada: el servidor entrega los textos. -->
<script setup>
import EstadoVacio from "../componentes/EstadoVacio.vue";

defineProps({
  codigo: { type: Number, required: true },
  icono: { type: String, required: true },
  titulo_error: { type: String, required: true },
  texto: { type: String, required: true },
  etiqueta_boton: { type: String, required: true },
  inicio_url: { type: String, required: true },
});
</script>

<template>
  <div class="gt-container gt-container--narrow gt-error">
    <span class="gt-error__codigo" aria-hidden="true">{{ codigo }}</span>
    <div class="gt-card text-center">
      <EstadoVacio :icono="icono" :titulo="titulo_error" :texto="texto" :accion="{ etiqueta: etiqueta_boton, url: inicio_url }" :nivel="1" />
      <p class="gt-text-muted mb-0">Error {{ codigo }}</p>
    </div>
  </div>
</template>
