<!-- Pestaña «Historial» de la ficha: evaluaciones con cámara, de la más reciente a la más antigua. -->
<script setup>
import { computed } from "vue";
import Chip from "../Chip.vue";
import Paginacion from "../Paginacion.vue";
import TablaDatos from "../TablaDatos.vue";
import { fechaHora } from "../../lib/formato.js";
import { urlFor } from "../../lib/rutas.js";

const props = defineProps({
  historial: { type: Object, default: null },
  urls_historial: { type: Object, default: () => ({}) },
  nombre: { type: String, required: true },
  id_paciente: { type: Number, required: true },
});
const base = [{ clave: "fecha", etiqueta: "Fecha" }, { clave: "ejercicio", etiqueta: "Ejercicio" }, { clave: "repeticiones", etiqueta: "Repeticiones" },
  { clave: "duracion", etiqueta: "Duración" }, { clave: "lugar", etiqueta: "Dónde" }, { clave: "alertas", etiqueta: "Calidad" }];
// La columna del video solo aparece si alguna serie de esta página tiene uno vigente; una serie sin video (o con el video ya vencido) no muestra nada.
const columnas = computed(() => (props.historial && props.historial.filas.some((f) => f.video) ? [...base, { clave: "video", etiqueta: "Video" }] : base));
const LUGAR = { casa: { texto: "En casa", icono: "fa-solid fa-house" }, presencial: { texto: "Presencial", icono: "fa-solid fa-user-doctor" } };
const vacio = {
  icono: "fa-solid fa-clock-rotate-left", titulo: "Aún no hay evaluaciones con cámara", nivel: 3,
  texto: "Cuando evalúes a este paciente con la cámara (desde una rutina, o en «Tiempo real» eligiendo su nombre), el resultado quedará guardado aquí.",
  accion: { etiqueta: "Ir a las rutinas", url: urlFor("pacientes.ficha", { id_paciente: props.id_paciente, pestana: "rutinas" }) },
};
</script>

<template>
  <section aria-labelledby="titulo-pestana">
    <div class="gt-section-head"><h2 class="gt-section-head__title" id="titulo-pestana">Historial de evaluaciones con cámara</h2></div>
    <template v-if="historial">
      <p class="gt-text-muted">{{ historial.total }} {{ historial.total === 1 ? "evaluación registrada" : "evaluaciones registradas" }}, de la más reciente a la más antigua.</p>
      <TablaDatos :columnas="columnas" :filas="historial.filas" :caption="`Historial de evaluaciones de ${nombre}`" :vacio="vacio">
        <template #celda="{ fila, col }">
          <template v-if="col.clave === 'fecha'">{{ fechaHora(fila.fecha) }}</template>
          <template v-else-if="col.clave === 'ejercicio'"><strong>{{ fila.ejercicio }}</strong><template v-if="fila.categoria"> <span class="gt-text-muted">· {{ fila.categoria }}</span></template></template>
          <template v-else-if="col.clave === 'repeticiones'">{{ fila.repeticiones }}</template>
          <template v-else-if="col.clave === 'duracion'">{{ fila.duracion }}<template v-if="fila.motivo && fila.motivo !== 'Finalizada'"> <span class="gt-text-muted">({{ fila.motivo }})</span></template></template>
          <Chip v-else-if="col.clave === 'lugar'" tipo="etiqueta" :texto="(LUGAR[fila.lugar] || LUGAR.presencial).texto" :icono="(LUGAR[fila.lugar] || LUGAR.presencial).icono" />
          <template v-else-if="col.clave === 'alertas'">
            <template v-if="fila.alertas.length"><template v-for="a in fila.alertas" :key="a"><Chip tipo="etiqueta" :texto="a" icono="fa-solid fa-triangle-exclamation" /> </template></template>
            <span v-else class="gt-text-muted">Sin alertas</span>
          </template>
          <template v-else-if="col.clave === 'video'">
            <template v-if="fila.video">
              <a :href="urlFor('grabaciones.ver', { id_grabacion: fila.video.id })">Ver video<span class="visually-hidden"> de {{ fila.ejercicio }} del {{ fechaHora(fila.fecha) }}</span></a>
              <span v-if="fila.video.elimina" class="gt-text-muted d-block">se elimina el {{ fila.video.elimina }}</span>
            </template>
          </template>
        </template>
      </TablaDatos>
      <Paginacion :pagina="historial.pagina" :paginas-total="historial.paginas_total" :url-anterior="urls_historial.anterior" :url-siguiente="urls_historial.siguiente"
                  etiqueta="Paginación del historial" />
    </template>
  </section>
</template>
