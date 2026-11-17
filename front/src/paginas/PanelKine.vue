<!--
  Panel del kinesiólogo: todos sus pacientes en una vista, con quién necesita atención primero (services/panel_kine.py). El nivel
  ordena a quién mirar; no es un diagnóstico. Cada fila dice POR QUÉ está donde está, y la actividad de las últimas semanas va como
  gráfico chico y también como texto para lectores de pantalla.
-->
<script setup>
import { computed, inject } from "vue";
import Avatar from "../componentes/Avatar.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import GraficoBarras from "../componentes/GraficoBarras.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { fechaDia } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  filas: { type: Array, default: () => [] },
  grupo: { type: Object, default: null },
  error_carga: { type: Boolean, default: false },
  semanas: { type: Number, default: 8 },
  nota: { type: String, default: "" },
});
const pagina = inject("pagina");
const columnas = [
  { clave: "nombre", etiqueta: "Paciente" }, { clave: "nivel", etiqueta: "Nivel" }, { clave: "semana", etiqueta: "Esta semana" },
  { clave: "actividad", etiqueta: "Actividad por semana", ocultarBajo: "md" }, { clave: "lugar", etiqueta: "Casa · Presencial", ocultarBajo: "md" },
  { clave: "calidad", etiqueta: "Sin alertas", ocultarBajo: "md" },
  { clave: "ultima", etiqueta: "Última actividad", ocultarBajo: "xl" },
];
const vacio = {
  icono: "fa-solid fa-users", titulo: "Aún no tienes pacientes", texto: "Registra a tu primer paciente para ver aquí cómo van.",
  accion: { etiqueta: "Registrar paciente", url: urlFor("pacientes.nuevo") },
};
const porcentaje = (c) => (c === null || c === undefined ? "—" : `${Math.round(c * 100)} %`);
const textoActividad = (f) => `Días con actividad en las últimas ${props.semanas} semanas, de la más antigua a la más reciente: ${f.mini ? f.mini.barras.map((b) => b.valor).join(", ") : "sin datos"}.`;
const resumenes = computed(() => (props.grupo ? [
  { clave: "atencion", n: props.grupo.atencion, etiqueta: "Necesitan atención" }, { clave: "revisar", n: props.grupo.revisar, etiqueta: "Para revisar" },
  { clave: "al_dia", n: props.grupo.al_dia, etiqueta: "Al día" }, { clave: "sin_datos", n: props.grupo.sin_datos, etiqueta: "Sin datos" },
] : []));
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Panel de pacientes" :descripcion="`Cómo va cada persona que atiendes en ${pagina.brand.nombre}: a quién mirar primero.`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Panel' }]">
      <a v-if="!error_carga && filas.length" class="btn btn-outline-secondary" :href="urlFor('panel.datos_xlsx')" download>
        <i class="fa-solid fa-file-excel" aria-hidden="true"></i> Descargar todo (Excel)</a>
    </EncabezadoPagina>

    <div v-if="error_carga" class="gt-card">
      <p>No pudimos cargar el panel. Intenta de nuevo.</p>
      <a class="btn btn-primary" :href="urlFor('panel.resumen')">Reintentar</a>
    </div>
    <template v-else>
      <ul v-if="grupo && filas.length" class="gt-panel-resumen" aria-label="Pacientes por nivel">
        <li v-for="r in resumenes" :key="r.clave" class="gt-card gt-panel-resumen__item">
          <span class="gt-panel-resumen__n">{{ r.n }}</span>
          <Chip tipo="nivel" :valor="r.clave" :texto="r.etiqueta" />
        </li>
      </ul>

      <TablaDatos :columnas="columnas" :filas="filas" caption="Pacientes ordenados por quién necesita atención primero" :vacio="vacio">
        <template #celda="{ fila, col }">
          <template v-if="col.clave === 'nombre'">
            <a class="gt-person-link" :href="urlFor('pacientes.ficha', { id_paciente: fila.id, pestana: 'evolucion' })"><Avatar :nombre="fila.nombre" :tamano="36" /><span>{{ fila.nombre }}</span></a>
            <ul v-if="fila.motivos.length" class="gt-panel-motivos"><li v-for="m in fila.motivos" :key="m">{{ m }}</li></ul>
          </template>
          <span v-else-if="col.clave === 'nivel'" class="gt-panel-nivel"><Chip tipo="nivel" :valor="fila.nivel" /></span>
          <template v-else-if="col.clave === 'semana'">{{ fila.sesiones_semana }} {{ fila.sesiones_semana === 1 ? "día" : "días" }}</template>
          <GraficoBarras v-else-if="col.clave === 'actividad'" :grafico="fila.mini" :descripcion="textoActividad(fila)" ultima-en-curso mini />
          <template v-else-if="col.clave === 'lugar'"><span :aria-label="`${fila.lugares.casa} días en casa y ${fila.lugares.presencial} presenciales en las últimas ${fila.lugares.semanas} semanas`">{{ fila.lugares.casa }} · {{ fila.lugares.presencial }}</span></template>
          <template v-else-if="col.clave === 'calidad'">{{ porcentaje(fila.calidad_reciente) }}</template>
          <template v-else-if="col.clave === 'ultima'">{{ fila.ultima_actividad ? fechaDia(fila.ultima_actividad) : "—" }}</template>
        </template>
        <template #acciones="{ fila }">
          <div class="gt-actions-row gt-actions-row--end">
            <a class="btn btn-outline-secondary gt-panel-ver" :href="urlFor('pacientes.ficha', { id_paciente: fila.id, pestana: 'evolucion' })" :aria-label="`Ver la evolución de ${fila.nombre}`">Ver evolución</a>
          </div>
        </template>
      </TablaDatos>

      <p v-if="filas.length" class="gt-text-muted mt-3">El nivel ordena a quién mirar primero; no es un diagnóstico. <strong>Atención:</strong> lleva más días sin actividad que el umbral, o la calidad de su movimiento viene bajando. <strong>Revisar:</strong> entrena menos que antes, solo entrena cuando viene al centro o tiene ejercicios de fuerza por ajustar. «Casa · Presencial» son los días de las últimas 4 semanas en que entrenó sola y con el kinesiólogo. «Sin alertas» es la proporción de repeticiones sin alertas en las últimas 4 semanas; la actividad es de las últimas {{ semanas }}. Los criterios son provisionales hasta que el cliente los confirme.</p>
      <p v-if="filas.some((f) => f.sugerencias.length)" class="gt-text-muted">{{ nota }}</p>
    </template>
  </div>
</template>
