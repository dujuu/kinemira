<!--
  Gráfico de puntos de una serie (HU-23), en SVG: sin biblioteca. Une los datos REALES con una línea (si hay más de uno); no dibuja una
  línea de tendencia. La misma información va en una tabla, para quien no ve el gráfico. `grafico` viene de services/evolucion.py
  (puntos ya en coordenadas); `descripcion` es el texto para lectores de pantalla. Reemplaza al macro components/serie_puntos.html.
-->
<script setup>
defineProps({ grafico: { type: Object, default: null }, descripcion: { type: String, default: "" } });
</script>

<template>
  <svg v-if="grafico" class="gt-serie" :viewBox="`0 0 ${grafico.ancho} ${grafico.alto}`" :width="grafico.ancho" :height="grafico.alto" role="img" :aria-label="descripcion">
    <line class="gt-serie__eje" x1="14" :y1="grafico.alto - 14" :x2="grafico.ancho - 14" :y2="grafico.alto - 14" />
    <polyline v-if="grafico.une" class="gt-serie__linea" :points="grafico.linea" pathLength="1" />
    <circle v-for="(p, i) in grafico.puntos" :key="i" class="gt-serie__punto" :cx="p.x" :cy="p.y" r="5" />
  </svg>
</template>
