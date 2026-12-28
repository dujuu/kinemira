<!--
  Pestaña «Evolución» de la ficha (HU-23, HU-25): plan actual, adherencia, una serie por ejercicio y forma de medir, y observaciones.
  Con menos de tres sesiones solo se muestran los datos: sin tendencia.
-->
<script setup>
import { inject } from "vue";
import CampoForm from "../CampoForm.vue";
import ModalConfirmar from "../ModalConfirmar.vue";
import SeriePuntos from "../SeriePuntos.vue";
import RendimientoGeneral from "./RendimientoGeneral.vue";
import AnularConMotivo from "./AnularConMotivo.vue";
import AvisoAnulada from "./AvisoAnulada.vue";
import SugerenciasProgresion from "./SugerenciasProgresion.vue";
import { fechaDia } from "../../lib/formato.js";
import { urlFor } from "../../lib/rutas.js";

defineProps({
  seguimiento: { type: Object, default: null },
  nombre: { type: String, required: true },
  id_paciente: { type: Number, required: true },
  val_observacion: { type: Object, default: () => ({}) },
  err_observacion: { type: Object, default: () => ({}) },
});
const pagina = inject("pagina");
const capitalizar = (t) => (t ? t.charAt(0).toUpperCase() + t.slice(1).toLowerCase() : "");
const alReves = (lista) => [...lista].reverse();
const porcentaje = (calidad) => `${Math.round(calidad * 100)} %`;
const estadoSemana = (s) => (s.estado === "en_curso" ? "Semana en curso" : s.hechas >= s.esperadas ? "Cumplida" : "Incompleta");
const descripcionSerie = (s) => `${s.nombre}: ${s.unidad} por sesión. ${s.puntos.map((p) => p.valor).join(", ")}`;
</script>

<template>
  <section aria-labelledby="titulo-pestana">
    <div class="gt-section-head">
      <h2 class="gt-section-head__title" id="titulo-pestana">Evolución de {{ nombre }}</h2>
      <div v-if="seguimiento" class="gt-actions-row">
        <a class="btn btn-outline-secondary" :href="urlFor('seguimiento.reporte_pdf', { id_paciente })" download>
          <i class="fa-solid fa-file-pdf" aria-hidden="true"></i> Descargar reporte (PDF)</a>
        <a class="btn btn-outline-secondary" :href="urlFor('seguimiento.datos_xlsx', { id_paciente })" download>
          <i class="fa-solid fa-file-excel" aria-hidden="true"></i> Descargar datos (Excel)</a>
      </div>
    </div>

    <p v-if="!seguimiento" class="gt-text-muted">No se pudo cargar la evolución. Intenta de nuevo.</p>
    <template v-else>
      <!-- plan actual y acceso directo a ajustarlo (HU-25) -->
      <div class="gt-card mb-4" aria-labelledby="titulo-plan">
        <h3 class="h5" id="titulo-plan">Plan actual</h3>
        <template v-if="seguimiento.vigente">
          <p class="mb-2"><strong>{{ seguimiento.vigente.Capsulas ? seguimiento.vigente.Capsulas.nombre : "Cápsula" }}</strong>,
            del {{ fechaDia(seguimiento.vigente.fecha_inicio, true) }} al {{ fechaDia(seguimiento.vigente.fecha_termino, true) }}.</p>
          <div class="gt-actions-row">
            <button type="button" class="btn btn-primary" data-confirm-target="#confirmar-ajustar-plan" :data-confirm-action="urlFor('seguimiento.ajustar', { id_paciente })">Ajustar el plan</button>
            <a class="btn btn-outline-secondary" :href="urlFor('pacientes.ficha', { id_paciente, pestana: 'programa' })">Ver el programa</a>
          </div>
          <p class="gt-text-muted mt-2 mb-0">Ajustar no borra nada: la cápsula actual termina hoy y queda en el historial con lo que {{ nombre }} hizo; el cambio se hace en una copia que rige desde mañana.</p>
        </template>
        <template v-else>
          <p class="mb-2">{{ nombre }} no tiene una cápsula vigente hoy.</p>
          <a class="btn btn-outline-secondary" :href="urlFor('pacientes.ficha', { id_paciente, pestana: 'programa' })">Asignar una cápsula</a>
        </template>
      </div>

      <!-- sugerencias de progresión de los ejercicios de fuerza (protocolo SENAMA) -->
      <SugerenciasProgresion :sugerencias="seguimiento.sugerencias" :nota="seguimiento.nota_sugerencias" :nombre="nombre" />

      <!-- adherencia: sesiones esperadas contra hechas (HU-24) -->
      <div v-if="seguimiento.adherencia" class="gt-card mb-4" aria-labelledby="titulo-adherencia" id="adherencia">
        <h3 class="h5" id="titulo-adherencia">Adherencia al plan</h3>
        <div v-if="seguimiento.adherencia.alerta" class="alert gt-alert gt-alert--danger mb-3" role="status">
          <i class="fa-solid fa-triangle-exclamation gt-alert__icon" aria-hidden="true"></i>
          <div class="gt-alert__body"><strong class="gt-alert__title">Sin actividad reciente</strong>
            {{ nombre }} lleva {{ seguimiento.adherencia.dias_sin_actividad }} días sin hacer ejercicios<template v-if="seguimiento.adherencia.ultima_actividad"> (la última vez fue el {{ fechaDia(seguimiento.adherencia.ultima_actividad, true) }})</template>. Se avisa desde los {{ seguimiento.adherencia.umbral }} días.</div>
        </div>
        <p v-else-if="seguimiento.adherencia.ultima_actividad" class="mb-2">Última actividad: <strong>{{ fechaDia(seguimiento.adherencia.ultima_actividad, true) }}</strong>.</p>
        <p v-else class="mb-2">{{ nombre }} aún no ha hecho ejercicios con este plan.</p>
        <p class="mb-2">
          <template v-if="seguimiento.adherencia.porcentaje === null">Todavía no hay una semana completa para comparar. </template>
          <template v-else>Ha hecho <strong>{{ seguimiento.adherencia.hechas }} de {{ seguimiento.adherencia.esperadas }}</strong> sesiones esperadas en las semanas cerradas (<strong>{{ seguimiento.adherencia.porcentaje }} %</strong>). </template>
          El plan pide {{ seguimiento.adherencia.frecuencia }} {{ seguimiento.adherencia.frecuencia === 1 ? "vez" : "veces" }} por semana.</p>
        <table class="table table-sm">
          <caption class="visually-hidden">Sesiones esperadas y hechas por semana</caption>
          <thead><tr><th scope="col">Semana</th><th scope="col">Esperadas</th><th scope="col">Hechas</th><th scope="col">Estado</th></tr></thead>
          <tbody>
            <tr v-for="s in alReves(seguimiento.adherencia.semanas)" :key="s.desde">
              <td>{{ fechaDia(s.desde) }} al {{ fechaDia(s.hasta) }}</td><td>{{ s.esperadas }}</td><td>{{ s.hechas }}</td><td>{{ estadoSemana(s) }}</td>
            </tr>
          </tbody>
        </table>
        <p class="gt-text-muted mb-0">Una sesión es un día en que {{ nombre }} guardó al menos un ejercicio. La semana en curso no cuenta en el porcentaje. Los días sin actividad desde los que se avisa los define el cliente; hoy son {{ seguimiento.adherencia.umbral }}.</p>
      </div>

      <!-- rendimiento general: semana a semana y en total -->
      <RendimientoGeneral :rendimiento="seguimiento.rendimiento" :nombre="nombre" />

      <!-- series por ejercicio (HU-23) -->
      <template v-if="seguimiento.series && seguimiento.series.length">
        <div class="gt-cards-grid">
          <article v-for="(s, i) in seguimiento.series" :key="i" class="gt-card" :aria-labelledby="`serie-${i + 1}`">
            <h3 class="gt-cards-grid__title" :id="`serie-${i + 1}`">{{ s.nombre }}</h3>
            <p class="gt-cards-grid__meta">{{ s.sesiones }} {{ s.sesiones === 1 ? "sesión" : "sesiones" }} · {{ s.unidad }}{{ s.medicion === "tiempo" ? " (cuenta regresiva)" : " (con cámara)" }}</p>
            <SeriePuntos :grafico="s.grafico" :descripcion="descripcionSerie(s)" />
            <p v-if="s.sin_tendencia" class="gt-text-muted mb-2">Aún hay {{ s.sesiones === 1 ? "una sola sesión" : `${s.sesiones} sesiones` }}: se muestran los datos, sin tendencia. Con tres sesiones o más se puede comparar.</p>
            <p v-else class="mb-1"><strong>{{ capitalizar(s.unidad) }}:</strong> {{ s.texto_valor }}.</p>
            <p v-if="s.tiene_calidad && !s.sin_tendencia && s.texto_calidad" class="mb-1"><strong>Repeticiones sin alertas:</strong> {{ s.texto_calidad }}.</p>
            <table class="table table-sm mt-2">
              <caption class="visually-hidden">Datos de {{ s.nombre }} por sesión</caption>
              <thead><tr><th scope="col">Fecha</th><th scope="col">{{ capitalizar(s.unidad) }}</th><th v-if="s.tiene_calidad" scope="col">Sin alertas</th></tr></thead>
              <tbody>
                <tr v-for="(p, j) in alReves(s.puntos)" :key="j">
                  <td>{{ fechaDia(p.fecha) }}</td><td>{{ p.valor }}</td><td v-if="s.tiene_calidad">{{ p.calidad !== null && p.calidad !== undefined ? porcentaje(p.calidad) : "—" }}</td>
                </tr>
              </tbody>
            </table>
          </article>
        </div>
        <p class="gt-text-muted mt-3">«Sin alertas» es la proporción de repeticiones sin repetición incompleta, movimiento brusco, asimetría ni error de forma, calculada sobre los avisos que registra la cámara. Solo se compara el mismo ejercicio medido de la misma forma.</p>
      </template>
      <div v-else class="gt-card"><p class="mb-0">Aún no hay resultados medidos de {{ nombre }}. Cuando haga sus ejercicios con la cámara o con cuenta regresiva, aquí verás cómo evoluciona.</p></div>

      <div v-if="seguimiento.declaradas && seguimiento.declaradas.length" class="gt-card mt-3">
        <h3 class="h6">Ejercicios sin medición</h3>
        <ul class="mb-0"><li v-for="d in seguimiento.declaradas" :key="d.nombre">{{ d.nombre }}: lo hizo en {{ d.dias }} {{ d.dias === 1 ? "día" : "días" }} (lo declaró; no hay número que comparar).</li></ul>
      </div>

      <!-- observaciones fechadas (HU-25) -->
      <div class="gt-card mt-4" aria-labelledby="titulo-observaciones" id="observaciones">
        <h3 class="gt-section-head__title mb-3" id="titulo-observaciones">Observaciones</h3>
        <form method="post" :action="urlFor('seguimiento.observar', { id_paciente })">
          <input type="hidden" name="csrf_token" :value="pagina.csrf">
          <CampoForm nombre="texto" etiqueta="Anota lo que observas" tipo="textarea" :valor="val_observacion.texto" :error="err_observacion.texto" requerido :maxlength="1000" />
          <p class="gt-text-muted">Quedará en la ficha de <strong>{{ nombre }}</strong>, fechada hoy, y no se puede modificar. Si te equivocas, puedes anularla con un motivo.</p>
          <div class="gt-actions-row"><button type="submit" class="btn btn-primary" data-loading-text="Guardando...">Guardar observación</button></div>
        </form>
        <ul v-if="seguimiento.observaciones && seguimiento.observaciones.length" class="gt-lista-observaciones mt-4">
          <li v-for="o in seguimiento.observaciones" :key="o.id"><strong>{{ fechaDia(o.fecha, true) }}</strong><br>
            <template v-if="o.anulada"><s>{{ o.texto }}</s><AvisoAnulada :anulada="o.anulada" /></template>
            <template v-else>{{ o.texto }}
              <AnularConMotivo :id="`motivo-observacion-${o.id}`" que="observación" :descripcion="`la observación del ${fechaDia(o.fecha, true)}`"
                               :accion="urlFor('seguimiento.anular_observacion', { id_paciente, id_observacion: o.id })" /></template>
          </li>
        </ul>
        <p v-else class="gt-text-muted mt-3 mb-0">Aún no hay observaciones.</p>
      </div>
    </template>
  </section>
  <ModalConfirmar id="confirmar-ajustar-plan" titulo="¿Ajustar el plan?"
                  cuerpo="Se crea una copia de la cápsula vigente para que la edites y rige desde mañana. La cápsula actual termina hoy y queda en el historial con todo lo que el paciente hizo."
                  confirmar-etiqueta="Crear la copia y editarla" confirmar-estilo="primary" />
</template>
