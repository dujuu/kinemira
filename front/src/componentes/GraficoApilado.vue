<!--
  Barras apiladas de los días con actividad por semana, partidas en «en casa» (abajo, sólido) y «presencial» (arriba, rayado): el
  rayado hace que se distingan sin depender del color. La base es siempre cero. La misma información va en una tabla junto al gráfico;
  `descripcion` es el texto para lectores de pantalla. `grafico` viene de services/panel.py (`barras_apiladas`).
-->
<script setup>
defineProps({
  grafico: { type: Object, default: null },
  descripcion: { type: String, default: "" },
});
</script>

<template>
  <div v-if="grafico">
    <svg class="gt-barras" :viewBox="`0 0 ${grafico.ancho} ${grafico.alto}`" :width="grafico.ancho" :height="grafico.alto" role="img" :aria-label="descripcion">
      <defs>
        <pattern id="gt-rayas-lugar" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(45)">
          <rect width="5" height="5" class="gt-rayas__fondo" />
          <line x1="0" y1="0" x2="0" y2="5" class="gt-rayas__linea" />
        </pattern>
      </defs>
      <line class="gt-serie__eje" x1="14" :y1="grafico.alto - 14" :x2="grafico.ancho - 14" :y2="grafico.alto - 14" />
      <template v-for="(b, i) in grafico.barras" :key="i">
        <rect v-if="b.casa.alto > 0" class="gt-barras__lugar gt-barras__lugar--casa" :x="b.x" :y="b.casa.y" :width="b.ancho" :height="b.casa.alto" />
        <rect v-if="b.presencial.alto > 0" class="gt-barras__lugar gt-barras__lugar--presencial" :x="b.x" :y="b.presencial.y" :width="b.ancho" :height="b.presencial.alto" />
      </template>
    </svg>
    <ul class="gt-leyenda" aria-hidden="true">
      <li><svg width="14" height="14"><rect class="gt-barras__lugar gt-barras__lugar--casa" x="1" y="1" width="12" height="12" /></svg> En casa</li>
      <li><svg width="14" height="14"><rect class="gt-barras__lugar gt-barras__lugar--presencial" x="1" y="1" width="12" height="12" /></svg> Presencial</li>
    </ul>
  </div>
</template>
