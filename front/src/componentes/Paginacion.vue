<!--
  Paginación Anterior / Página N de M / Siguiente (solo si hay más de una página). Reemplaza al macro components/paginacion.html.
  Las URL las calcula el servidor (conservan los filtros); null desactiva el botón. `paginas` (opcional): [{n, url, actual}] para
  mostrar los números de página como en el listado de usuarios.
-->
<script setup>
defineProps({
  pagina: { type: Number, default: 1 },
  paginasTotal: { type: Number, default: 1 },
  urlAnterior: { type: String, default: null },
  urlSiguiente: { type: String, default: null },
  etiqueta: { type: String, required: true },
  paginas: { type: Array, default: null },
});
</script>

<template>
  <nav v-if="paginasTotal > 1" class="mt-4" :aria-label="etiqueta">
    <ul class="pagination justify-content-center flex-wrap">
      <li :class="['page-item', { disabled: !urlAnterior }]">
        <a v-if="urlAnterior" class="page-link" :href="urlAnterior">Anterior</a>
        <span v-else class="page-link" aria-disabled="true">Anterior</span>
      </li>
      <template v-if="paginas">
        <li v-for="pg in paginas" :key="pg.n" :class="['page-item', { active: pg.actual }]">
          <a class="page-link" :href="pg.url" :aria-current="pg.actual ? 'page' : undefined">{{ pg.n }}</a>
        </li>
      </template>
      <li v-else class="page-item disabled"><span class="page-link">Página {{ pagina }} de {{ paginasTotal }}</span></li>
      <li :class="['page-item', { disabled: !urlSiguiente }]">
        <a v-if="urlSiguiente" class="page-link" :href="urlSiguiente">Siguiente</a>
        <span v-else class="page-link" aria-disabled="true">Siguiente</span>
      </li>
    </ul>
  </nav>
</template>
