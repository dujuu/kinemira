<!--
  Sugerencias de progresión de los ejercicios de fuerza (regla del protocolo SENAMA 2016, protocolo 15). Solo SUGIERE: decide el
  kinesiólogo. Cada una dice en qué datos se basa. Sin sugerencias no ocupa espacio: una línea que explica qué mira el sistema.
  Los datos salen de services/progresion.py.
-->
<script setup>
defineProps({
  sugerencias: { type: Array, default: () => [] },
  nota: { type: String, default: "" },
  nombre: { type: String, required: true },
});
const ICONOS = { subir: "fa-solid fa-arrow-up", bajar: "fa-solid fa-arrow-down", tecnica: "fa-solid fa-magnifying-glass" };
const NIVEL = { subir: "success", bajar: "warning", tecnica: "info" };
</script>

<template>
  <div v-if="sugerencias.length" class="gt-card mb-4" aria-labelledby="titulo-sugerencias" id="sugerencias">
    <h3 class="h5" id="titulo-sugerencias">Sugerencias de progresión</h3>
    <div v-for="s in sugerencias" :key="s.id_ejercicio" :class="['alert gt-alert mb-2', `gt-alert--${NIVEL[s.accion]}`]" role="status">
      <i :class="[ICONOS[s.accion], 'gt-alert__icon']" aria-hidden="true"></i>
      <div class="gt-alert__body"><strong class="gt-alert__title">{{ s.titulo }}: {{ s.nombre }}</strong> {{ s.texto }}</div>
    </div>
    <p class="gt-text-muted mt-3 mb-0">{{ nota }}</p>
  </div>
  <p v-else class="gt-text-muted mb-4" id="sugerencias">Sin sugerencias de progresión por ahora: se revisan los ejercicios de fuerza de {{ nombre }} (con cámara, en repeticiones) cuando tiene dos sesiones seguidas por encima de 15 repeticiones por serie o por debajo de 8.</p>
</template>
