<!-- Pestaña «Historial» de la ficha: evaluaciones con cámara, de la más reciente a la más antigua. -->
<script setup>
import { computed } from "vue";
import Chip from "../Chip.vue";
import Paginacion from "../Paginacion.vue";
import TablaDatos from "../TablaDatos.vue";
import AnularConMotivo from "./AnularConMotivo.vue";
import AvisoAnulada from "./AvisoAnulada.vue";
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
  texto: "Cuando evalúes a este paciente con la cámara (en «Tiempo real» eligiendo su nombre), el resultado quedará guardado aquí.",
  accion: { etiqueta: "Ir a su programa", url: urlFor("pacientes.ficha", { id_paciente: props.id_paciente, pestana: "programa" }) },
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
          <template v-else-if="col.clave === 'ejercicio'"><s v-if="fila.anulada">{{ fila.ejercicio }}</s><strong v-else>{{ fila.ejercicio }}</strong><template v-if="fila.categoria"> <span class="gt-text-muted">· {{ fila.categoria }}</span></template><AvisoAnulada v-if="fila.anulada" :anulada="fila.anulada" /></template>
          <template v-else-if="col.clave === 'repeticiones'"><s v-if="fila.anulada">{{ fila.repeticiones }}</s><template v-else>{{ fila.repeticiones }}</template></template>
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
        <template #acciones="{ fila }">
          <AnularConMotivo v-if="!fila.anulada" :id="`motivo-registro-${fila.id}`" que="evaluación" :descripcion="`${fila.ejercicio} del ${fechaHora(fila.fecha)}`"
                           :pagina_actual="historial.pagina" :accion="urlFor('seguimiento.anular_registro', { id_paciente, id_registro: fila.id })" />
        </template>
      </TablaDatos>
      <Paginacion :pagina="historial.pagina" :paginas-total="historial.paginas_total" :url-anterior="urls_historial.anterior" :url-siguiente="urls_historial.siguiente"
                  etiqueta="Paginación del historial" />
    </template>
  </section>
</template>
