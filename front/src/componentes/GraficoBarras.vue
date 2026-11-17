<!--
  Gráfico de barras de un valor por semana, en SVG y sin biblioteca. La base es siempre cero, para que el alto de cada barra sea
  comparable. La misma información va SIEMPRE en una tabla junto al gráfico (quien no lo ve la lee ahí); `descripcion` es el texto
  para lectores de pantalla. `grafico` viene de services/panel.py (barras ya en coordenadas). `ultimaEnCurso`: la última barra es una
  semana que todavía no termina y se dibuja más suave. `mini`: versión chica para una fila de tabla.
-->
<script setup>
defineProps({
  grafico: { type: Object, default: null },
  descripcion: { type: String, default: "" },
  ultimaEnCurso: { type: Boolean, default: false },
  mini: { type: Boolean, default: false },
});
</script>

<template>
  <svg v-if="grafico" :class="['gt-barras', mini ? 'gt-barras--mini' : '']" :viewBox="`0 0 ${grafico.ancho} ${grafico.alto}`"
       :width="grafico.ancho" :height="grafico.alto" role="img" :aria-label="descripcion">
    <line class="gt-serie__eje" :x1="mini ? 2 : 14" :y1="grafico.alto - (mini ? 2 : 14)" :x2="grafico.ancho - (mini ? 2 : 14)" :y2="grafico.alto - (mini ? 2 : 14)" />
    <rect v-for="(b, i) in grafico.barras" :key="i" :class="['gt-barras__barra', ultimaEnCurso && i === grafico.barras.length - 1 ? 'gt-barras__barra--en-curso' : '']"
          :x="b.x" :y="b.y" :width="b.ancho" :height="b.alto" rx="2" />
  </svg>
</template>
