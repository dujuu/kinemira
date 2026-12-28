<!--
  Compositor de cápsulas: datos, secuencia de ejercicios con su dosis y duración estimada (reemplaza a views/kine/CRUDcapsulas/formCapsula.html).
  Agregar, quitar, subir y bajar un ejercicio NO guardan nada: se mandan al servidor, que devuelve la pantalla con la secuencia ya cambiada, y aquí
  se actualiza sin recargar la página (antes lo hacía htmx). «Guardar» es un envío normal. Si el envío sin recarga falla, se hace el envío normal.
-->
<script setup>
import { computed, inject, nextTick, reactive, ref } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import { enviarYLeer } from "../lib/navegar.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  id_capsula: { type: Number, default: null },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  filas: { type: Array, default: () => [] },
  errores_filas: { type: Array, default: () => [] },
  catalogo: { type: Object, default: () => ({}) },
  niveles: { type: Object, default: () => ({}) },
  duracion_texto: { type: String, default: "" },
  duracion_aproximada: { type: Boolean, default: false },
  opciones_objetivo: { type: Array, default: () => [] },
  opciones_apoyo: { type: Array, default: () => [] },
  grupos: { type: Array, default: () => [] },
  opciones_nivel: { type: Object, default: () => ({}) },
  niveles_otago: { type: Array, default: () => [] },
  maximo: { type: Number, default: 10 },
});
const pagina = inject("pagina");
const estado = reactive({ ...props });
const formulario = ref(null);
const accionUrl = computed(() => (props.id_capsula ? urlFor("capsulas.editar", { id_capsula: props.id_capsula }) : urlFor("capsulas.nueva")));
const vuelta = ref(0);           // cambia con cada respuesta: las filas se dibujan de nuevo con lo que devolvió el servidor
const ocupado = ref(false);      // mientras el servidor responde no se puede tocar el formulario: lo que se escribiera se perdería
const lleno = computed(() => estado.filas.length >= estado.maximo);
const ejercicioDe = (fila) => estado.catalogo[fila.fkIdEjercicio];
const nombreDe = (fila) => (ejercicioDe(fila) ? ejercicioDe(fila).nombre : "Ejercicio eliminado");
const nivelesDe = (fila) => estado.opciones_nivel[ejercicioDe(fila) && ejercicioDe(fila).id];
const tieneNiveles = (fila) => Boolean(ejercicioDe(fila) && estado.niveles[ejercicioDe(fila).id]);

let envioNormal = false;       // cuando el envío sin recargar no se pudo, se repite como envío normal y este manejador lo deja pasar

async function alEnviar(evento) {
  const boton = evento.submitter;
  if (envioNormal || !boton || boton.name !== "accion" || boton.value === "guardar") return;       // «Guardar» (o Enter en un campo): envío normal
  evento.preventDefault();
  evento.stopPropagation();       // ui.js marcaría «Guardando...» el botón de guardar: aquí no se guarda nada
  if (ocupado.value) return;
  ocupado.value = true;
  try {
    const respuesta = await enviarYLeer(formulario.value, boton, accionUrl.value, "CapsulaForm");
    if (!respuesta) { reintentarNormal(boton); return; }
    Object.assign(estado, respuesta.props);
    // Los campos no son reactivos a lo tecleado: si la fila se reutilizara por su posición, la dosis escrita en un ejercicio
    // quedaría en el que pasa a ocupar su lugar. Con otra clave, cada fila nace con los valores de SU ejercicio.
    vuelta.value += 1;
    ocupado.value = false;
    pagina.avisos = respuesta.avisos;
    await nextTick();
    devolverFoco(boton);
    if (window.GtUi) window.GtUi.init();
  } catch (e) {
    reintentarNormal(boton);
  }
}

// Al dibujar de nuevo las filas se pierde el foco: vuelve al mismo botón del ejercicio que se movió (o al siguiente si se quitó).
function devolverFoco(boton) {
  const [nombre, indice] = boton.value.split(":");
  const destino = { subir: Number(indice) - 1, bajar: Number(indice) + 1, quitar: Math.min(Number(indice), estado.filas.length - 1) }[nombre];
  if (destino === undefined) { boton.focus(); return; }
  const botones = [...formulario.value.querySelectorAll(`button[value$=":${destino}"]`)].filter((b) => !b.disabled);
  const elegido = botones.find((b) => b.value.startsWith(nombre)) || botones[0] || document.getElementById("nuevoEjercicio");
  if (elegido) elegido.focus();
}

// El servidor contestó con una redirección (p. ej. la sesión caducó) o la red falló: se manda como un formulario cualquiera, con su botón.
function reintentarNormal(boton) {
  envioNormal = true;
  ocupado.value = false;
  formulario.value.requestSubmit(boton);
}
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="id_capsula ? 'Editar cápsula' : 'Nueva cápsula'"
                      descripcion="Elige los ejercicios, ordénalos y define cuánto hará la persona de cada uno. Nada se guarda hasta que pulses «Guardar cápsula»."
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Cápsulas', url: urlFor('capsulas.listar') }, { etiqueta: id_capsula ? 'Editar' : 'Nueva' }]" />

    <form ref="formulario" method="post" :action="accionUrl" id="compositor" novalidate :inert="ocupado" :aria-busy="ocupado" @submit="alEnviar">
      <input type="hidden" name="csrf_token" :value="pagina.csrf">
      <!-- Primer botón del formulario: es el que se activa al pulsar Enter en un campo (guardar, nunca subir/quitar). -->
      <button type="submit" name="accion" value="guardar" class="visually-hidden" tabindex="-1" aria-hidden="true">Guardar cápsula</button>
      <p class="gt-form-legend">Los campos con * son obligatorios.</p>

      <section class="gt-card mb-4" aria-labelledby="titulo-datos">
        <h2 class="h5" id="titulo-datos">Datos de la cápsula</h2>
        <CampoForm nombre="nombre" etiqueta="Nombre" :valor="estado.valores.nombre" :error="estado.errores.nombre" requerido :maxlength="100" autocomplete="off"
                   placeholder="Ejemplo: Equilibrio y fuerza, semana 1" />
        <CampoForm nombre="objetivo" etiqueta="Objetivo" tipo="select" :valor="estado.valores.objetivo" :error="estado.errores.objetivo" requerido placeholder="Selecciona un objetivo"
                   :opciones="estado.opciones_objetivo" />
        <CampoForm nombre="notas" etiqueta="Notas" tipo="textarea" :valor="estado.valores.notas" :error="estado.errores.notas" :maxlength="500" :rows="2" />
      </section>

      <section class="gt-card mb-4" aria-labelledby="titulo-secuencia">
        <h2 class="h5" id="titulo-secuencia">Secuencia de ejercicios ({{ estado.filas.length }})</h2>
        <p v-if="estado.errores.secuencia" class="gt-field__error" role="alert"><i class="fa-solid fa-circle-exclamation" aria-hidden="true"></i> {{ estado.errores.secuencia }}</p>

        <ol v-if="estado.filas.length" class="gt-ejercicios-rutina">
          <li v-for="(fila, i) in estado.filas" :key="`${vuelta}-${i}`" class="gt-ejercicio-rutina">
            <span class="gt-ejercicio-rutina__pos" aria-hidden="true">{{ i + 1 }}</span>
            <div class="gt-ejercicio-rutina__texto w-100">
              <input type="hidden" :name="`items-${i}-fkIdEjercicio`" :value="fila.fkIdEjercicio">
              <strong>{{ nombreDe(fila) }}</strong>
              <span v-if="(estado.errores_filas[i] || {}).fkIdEjercicio" class="gt-field__error" role="alert">{{ estado.errores_filas[i].fkIdEjercicio }}</span>
              <span class="gt-ejercicio-rutina__meta"><template v-if="ejercicioDe(fila)">Se mide en {{ ejercicioDe(fila).unidad_dosis }}{{ ejercicioDe(fila).por_lado ? " · por cada lado" : "" }}{{ ejercicioDe(fila).usa_tobillera ? " · con pesa de tobillo" : "" }}</template></span>
              <div class="row g-2 mt-1">
                <div class="col-6 col-md-2"><CampoForm :nombre="`items-${i}-series`" etiqueta="Series" :valor="fila.series" :error="(estado.errores_filas[i] || {}).series" requerido inputmode="numeric" autocomplete="off" :maxlength="2" /></div>
                <div class="col-6 col-md-2"><CampoForm :nombre="`items-${i}-cantidad`" :etiqueta="`Cantidad${ejercicioDe(fila) ? ` (${ejercicioDe(fila).unidad_dosis})` : ''}`" :valor="fila.cantidad" :error="(estado.errores_filas[i] || {}).cantidad" requerido inputmode="numeric" autocomplete="off" :maxlength="3" /></div>
                <div class="col-6 col-md-2"><CampoForm :nombre="`items-${i}-descanso`" etiqueta="Descanso (s)" :valor="fila.descanso" :error="(estado.errores_filas[i] || {}).descanso" inputmode="numeric" autocomplete="off" :maxlength="3" ayuda="Entre series." /></div>
                <div v-if="tieneNiveles(fila)" class="col-6 col-md-2"><CampoForm :nombre="`items-${i}-nivel`" etiqueta="Nivel" tipo="select" :valor="fila.nivel" :error="(estado.errores_filas[i] || {}).nivel" :opciones="nivelesDe(fila)" /></div>
                <input v-else type="hidden" :name="`items-${i}-nivel`" value="">
                <div class="col-12 col-md-3"><CampoForm :nombre="`items-${i}-apoyo`" etiqueta="Apoyo" tipo="select" :valor="fila.apoyo" :error="(estado.errores_filas[i] || {}).apoyo" :opciones="estado.opciones_apoyo" /></div>
                <div v-if="ejercicioDe(fila) && ejercicioDe(fila).usa_tobillera" class="col-6 col-md-2"><CampoForm :nombre="`items-${i}-tobillera`" etiqueta="Pesa (kg)" :valor="fila.tobillera" :error="(estado.errores_filas[i] || {}).tobillera" inputmode="decimal" autocomplete="off" :maxlength="4" ayuda="Hasta 20 kg." /></div>
                <input v-else type="hidden" :name="`items-${i}-tobillera`" value="">
              </div>
              <!-- Errores de campos que esta fila no muestra (solo llegan con un envío manipulado): que no queden mudos. -->
              <span v-if="(estado.errores_filas[i] || {}).tobillera && !(ejercicioDe(fila) && ejercicioDe(fila).usa_tobillera)" class="gt-field__error" role="alert">{{ estado.errores_filas[i].tobillera }}</span>
              <span v-if="(estado.errores_filas[i] || {}).nivel && !tieneNiveles(fila)" class="gt-field__error" role="alert">{{ estado.errores_filas[i].nivel }}</span>
            </div>
            <span class="gt-actions-row">
              <button type="submit" name="accion" :value="`subir:${i}`" class="btn btn-outline-secondary" :disabled="i === 0" :aria-label="`Subir ${nombreDe(fila)} (posición ${i + 1})`">Subir</button>
              <button type="submit" name="accion" :value="`bajar:${i}`" class="btn btn-outline-secondary" :disabled="i === estado.filas.length - 1" :aria-label="`Bajar ${nombreDe(fila)} (posición ${i + 1})`">Bajar</button>
              <button type="submit" name="accion" :value="`quitar:${i}`" class="btn btn-outline-danger" :aria-label="`Quitar ${nombreDe(fila)} de la cápsula (posición ${i + 1})`">Quitar</button>
            </span>
          </li>
        </ol>
        <p v-else class="gt-text-muted">La cápsula aún no tiene ejercicios. Agrégalos desde la lista de abajo.</p>

        <div class="row g-3 align-items-end mt-2">
          <div class="col-12 col-md-6">
            <label class="gt-field__label" for="nuevoEjercicio">Agregar un ejercicio de la biblioteca</label>
            <select class="form-select" id="nuevoEjercicio" name="nuevoEjercicio" :disabled="lleno">
              <option value="">Selecciona un ejercicio…</option>
              <optgroup v-for="[etiqueta, lista] in estado.grupos" :key="etiqueta" :label="etiqueta"><option v-for="e in lista" :key="e.id" :value="e.id">{{ e.nombre }}</option></optgroup>
            </select>
          </div>
          <div class="col-6 col-md-3">
            <label class="gt-field__label" for="nuevoNivel">Nivel inicial</label>
            <select class="form-select" id="nuevoNivel" name="nuevoNivel" :disabled="lleno">
              <option value="">Dosis habitual</option>
              <option v-for="n in estado.niveles_otago" :key="n" :value="n">Nivel {{ n }}</option>
            </select>
          </div>
          <div class="col-6 col-md-3">
            <button type="submit" name="accion" value="agregar" class="btn btn-outline-primary w-100" :disabled="lleno"><i class="fa-solid fa-plus" aria-hidden="true"></i> Agregar</button>
          </div>
        </div>
        <p class="gt-field__help mt-2">El nivel (A a D) propone la dosis de la Tabla 4 del Programa de Ejercicios de Otago; puedes ajustarla después.</p>
      </section>

      <section class="gt-card mb-4" aria-live="polite" aria-labelledby="titulo-duracion">
        <h2 class="h5" id="titulo-duracion">Duración estimada</h2>
        <p class="fs-4 mb-1"><strong>{{ estado.duracion_texto }}</strong></p>
        <p class="gt-text-muted mb-0">Se calcula con las series, la cantidad y los descansos; no incluye el tiempo de pasar de un ejercicio a otro.
          <template v-if="estado.duracion_aproximada"> Es aproximada: algunos tiempos (pasos, vueltas y repeticiones de equilibrio) aún se validan con el kinesiólogo.</template></p>
      </section>

      <div class="gt-actions-row">
        <button type="submit" name="accion" value="guardar" class="btn btn-primary" data-loading-text="Guardando...">Guardar cápsula</button>
        <a class="btn btn-outline-secondary" :href="urlFor('capsulas.listar')">Cancelar</a>
      </div>
    </form>
  </div>
</template>
