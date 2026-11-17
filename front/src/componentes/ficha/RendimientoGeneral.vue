<!--
  «Rendimiento general» de la pestaña Evolución: lo que la persona hizo semana a semana y en total (no ejercicio por ejercicio, eso
  viene debajo). Los datos salen de services/panel.py. Cada gráfico va con la tabla de las mismas semanas. Con menos de tres semanas
  cerradas con actividad se muestran los datos sin sugerir tendencia; la semana en curso nunca entra en la tendencia.
-->
<script setup>
import { computed } from "vue";
import GraficoApilado from "../GraficoApilado.vue";
import GraficoBarras from "../GraficoBarras.vue";
import SeriePuntos from "../SeriePuntos.vue";
import { fechaDia } from "../../lib/formato.js";

const props = defineProps({
  rendimiento: { type: Object, required: true },
  nombre: { type: String, required: true },
});
const t = computed(() => props.rendimiento.totales);
const porcentaje = (c) => (c === null || c === undefined ? "—" : `${Math.round(c * 100)} %`);
const semana = (s) => `${fechaDia(s.desde)} al ${fechaDia(s.hasta)}${s.en_curso ? " (en curso)" : ""}`;
const hayDatos = computed(() => t.value.series > 0);
const descRepeticiones = computed(() => `Repeticiones por semana, de la más antigua a la más reciente: ${props.rendimiento.semanas.map((s) => s.repeticiones).join(", ")}.`);
const descLugares = computed(() => `Días con actividad por semana, de la más antigua a la más reciente, en casa y presenciales: ${props.rendimiento.semanas.map((s) => `${s.dias_casa} y ${s.dias_presencial}`).join("; ")}.`);
const lugares = computed(() => props.rendimiento.lugares);
const descCalidad = computed(() => `Repeticiones sin alertas por semana: ${props.rendimiento.semanas.filter((s) => s.calidad !== null).map((s) => porcentaje(s.calidad)).join(", ")}.`);
</script>

<template>
  <div class="gt-card mb-4" aria-labelledby="titulo-rendimiento" id="rendimiento">
    <h3 class="h5" id="titulo-rendimiento">Rendimiento general</h3>
    <p v-if="!hayDatos" class="mb-0">Aún no hay resultados guardados de {{ nombre }}. Cuando haga sus ejercicios, aquí verás cuánto entrena cada semana y con qué calidad.</p>
    <template v-else>
      <p class="mb-2">Desde el <strong>{{ fechaDia(t.primera, true) }}</strong> hizo ejercicios en <strong>{{ t.sesiones }} {{ t.sesiones === 1 ? "día" : "días" }}</strong>
        ({{ t.dias_casa }} en casa y {{ t.dias_presencial }} presenciales):
        {{ t.series }} {{ t.series === 1 ? "serie" : "series" }}, {{ t.repeticiones }} repeticiones<template v-if="t.segundos"> y {{ t.segundos }} segundos</template>.
        <template v-if="t.calidad !== null">De sus repeticiones, <strong>{{ porcentaje(t.calidad) }}</strong> salieron sin alertas.</template></p>
      <div v-if="lugares.solo_presencial" class="alert gt-alert gt-alert--warning mb-3" role="status">
        <i class="fa-solid fa-house-circle-xmark gt-alert__icon" aria-hidden="true"></i>
        <div class="gt-alert__body"><strong class="gt-alert__title">Solo entrena cuando viene al centro</strong>
          En las últimas {{ lugares.semanas }} semanas hizo {{ lugares.presencial }} días presenciales y ninguno en casa. Puede que su plan sea presencial: es para preguntarle.</div>
      </div>
      <p v-if="rendimiento.sin_tendencia" class="gt-text-muted mb-3">Hay {{ rendimiento.semanas_comparadas }} {{ rendimiento.semanas_comparadas === 1 ? "semana cerrada" : "semanas cerradas" }} con actividad:
        por ahora se muestran solo los datos. Con tres semanas o más se puede comparar.</p>
      <template v-else>
        <p :class="rendimiento.texto_calidad ? 'mb-1' : 'mb-3'"><strong>Cantidad:</strong> {{ rendimiento.texto_volumen }}.</p>
        <p v-if="rendimiento.texto_calidad" class="mb-3"><strong>Calidad del movimiento:</strong> {{ rendimiento.texto_calidad }}.</p>
      </template>

      <div class="gt-cards-grid">
        <figure class="mb-0">
          <figcaption class="gt-cards-grid__meta">Repeticiones por semana</figcaption>
          <GraficoBarras :grafico="rendimiento.grafico_repeticiones" :descripcion="descRepeticiones" ultima-en-curso />
        </figure>
        <figure class="mb-0">
          <figcaption class="gt-cards-grid__meta">Días con actividad, en casa y presencial</figcaption>
          <GraficoApilado :grafico="rendimiento.grafico_lugares" :descripcion="descLugares" />
        </figure>
        <figure v-if="rendimiento.grafico_calidad" class="mb-0">
          <figcaption class="gt-cards-grid__meta">Repeticiones sin alertas, por semana</figcaption>
          <SeriePuntos :grafico="rendimiento.grafico_calidad" :descripcion="descCalidad" />
        </figure>
      </div>

      <table class="table table-sm mt-2">
        <caption class="visually-hidden">Lo que {{ nombre }} hizo en cada una de las últimas {{ rendimiento.semanas.length }} semanas</caption>
        <thead><tr><th scope="col">Semana</th><th scope="col">Días con actividad</th><th scope="col">En casa</th><th scope="col">Presencial</th><th scope="col">Series</th><th scope="col">Repeticiones</th><th scope="col">Segundos</th><th scope="col">Sin alertas</th></tr></thead>
        <tbody>
          <tr v-for="s in [...rendimiento.semanas].reverse()" :key="s.desde">
            <td>{{ semana(s) }}</td><td>{{ s.sesiones }}</td><td>{{ s.dias_casa }}</td><td>{{ s.dias_presencial }}</td><td>{{ s.series }}</td><td>{{ s.repeticiones }}</td><td>{{ s.segundos || "—" }}</td><td>{{ porcentaje(s.calidad) }}</td>
          </tr>
        </tbody>
      </table>
      <p class="gt-text-muted mb-0">«Sin alertas» es la proporción de repeticiones sin repetición incompleta, movimiento brusco, asimetría ni error de forma, calculada solo sobre lo que cuenta la cámara en repeticiones. «En casa» es lo que la persona hizo sola desde su pantalla; «presencial», lo que hizo con el kinesiólogo (un día con las dos formas cuenta en cada columna). Las semanas van de lunes a domingo; la que está en curso se muestra, pero no entra en la comparación.</p>
    </template>
  </div>
</template>
