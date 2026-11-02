<!--
  Tabla responsiva: tabla >= 768 px, tarjetas por fila < 768 px (sin scroll horizontal). Reemplaza al macro components/data_table.html.
  columnas: [{clave, etiqueta, ordenable, urlOrden, ocultarBajo ('xl'|'md'), alinear ('end'|'center')}]. La PRIMERA columna es el título
  de la tarjeta móvil. filas: lista de objetos. caption (obligatorio) nombra la tabla; orden: {clave, dir: 'asc'|'desc'}.
  vacio: {icono, titulo, texto, accion, accionSecundaria, nivel} se muestra si no hay filas.
  Slots: `celda` ({fila, col}) devuelve el contenido de una celda; `acciones` ({fila}) es la columna de acciones por fila
  (si no se usa, no hay columna de acciones). Cada celda lleva data-label (etiqueta en modo tarjeta) y roles ARIA explícitos.
-->
<script setup>
import EstadoVacio from "./EstadoVacio.vue";

defineProps({
  columnas: { type: Array, required: true },
  filas: { type: Array, required: true },
  caption: { type: String, required: true },
  orden: { type: Object, default: null },
  vacio: { type: Object, default: null },
  etiquetaAcciones: { type: String, default: "Acciones" },
});

const clases = (col) => [col.ocultarBajo ? `gt-col-hide-${col.ocultarBajo}` : "", col.alinear ? `gt-align-${col.alinear}` : ""].filter(Boolean);
const ariaSort = (col, orden) => {
  if (!(col.ordenable && col.urlOrden)) return undefined;
  if (!(orden && orden.clave === col.clave)) return "none";
  return orden.dir === "asc" ? "ascending" : "descending";
};
const iconoOrden = (col, orden) => (orden && orden.clave === col.clave ? (orden.dir === "asc" ? "fa-sort-up" : "fa-sort-down") : "fa-sort");
</script>

<template>
  <EstadoVacio v-if="!filas.length && vacio" :icono="vacio.icono" :titulo="vacio.titulo" :texto="vacio.texto" :accion="vacio.accion"
               :accion-secundaria="vacio.accionSecundaria" :nivel="vacio.nivel || 2" />
  <div v-else class="gt-table-wrap">
    <table class="table table-hover gt-table" role="table">
      <caption class="visually-hidden">{{ caption }}</caption>
      <thead role="rowgroup">
        <tr role="row">
          <th v-for="col in columnas" :key="col.clave" scope="col" role="columnheader" :class="clases(col)" :aria-sort="ariaSort(col, orden)">
            <a v-if="col.ordenable && col.urlOrden" class="gt-sort" :href="col.urlOrden">{{ col.etiqueta }}
              <i :class="['fa-solid', iconoOrden(col, orden)]" aria-hidden="true"></i></a>
            <template v-else>{{ col.etiqueta }}</template>
          </th>
          <th v-if="$slots.acciones" scope="col" role="columnheader" class="gt-align-end">{{ etiquetaAcciones }}</th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        <tr v-for="(fila, i) in filas" :key="fila.id ?? i" role="row">
          <td v-for="(col, j) in columnas" :key="col.clave" role="cell" :class="[j === 0 ? 'gt-table__title' : '', ...clases(col)].filter(Boolean)"
              :data-label="j === 0 ? undefined : col.etiqueta">
            <slot name="celda" :fila="fila" :col="col">{{ fila[col.clave] }}</slot>
          </td>
          <td v-if="$slots.acciones" role="cell" class="gt-table__actions"><slot name="acciones" :fila="fila" /></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
