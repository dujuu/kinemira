<!--
  Ficha del paciente del kinesiólogo, con sus pestañas (reemplaza a views/kine/CRUDpacientes/fichaPaciente.html y a _evolucion.html).
  Cada pestaña es un componente de componentes/ficha/; la pestaña vigente la fija el servidor (?pestana=) y cada una es una página.
-->
<script setup>
import { computed } from "vue";
import Avatar from "../componentes/Avatar.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import ModalConfirmar from "../componentes/ModalConfirmar.vue";
import FichaDatos from "../componentes/ficha/FichaDatos.vue";
import FichaEvolucion from "../componentes/ficha/FichaEvolucion.vue";
import FichaHistorial from "../componentes/ficha/FichaHistorial.vue";
import FichaPrograma from "../componentes/ficha/FichaPrograma.vue";
import FichaRutinas from "../componentes/ficha/FichaRutinas.vue";
import FichaSesiones from "../componentes/ficha/FichaSesiones.vue";
import { edadTexto } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  paciente: { type: Object, required: true },
  pestana: { type: String, default: "datos" },
  edicion: { type: Boolean, default: false },
  sesiones: { type: Array, default: () => [] },
  rutinas: { type: Array, default: () => [] },
  ejercicios_por_rutina: { type: Object, default: () => ({}) },
  historial: { type: Object, default: null },
  urls_historial: { type: Object, default: () => ({}) },
  programa: { type: Object, default: null },
  seguimiento: { type: Object, default: null },
  val_observacion: { type: Object, default: () => ({}) },
  err_observacion: { type: Object, default: () => ({}) },
  val_asignacion: { type: Object, default: () => ({}) },
  err_asignacion: { type: Object, default: () => ({}) },
  acceso_nuevo: { type: Object, default: null },
  error_carga: { type: Boolean, default: false },
  hoy: { type: String, default: "" },
  video_dias: { type: Number, default: 14 },
  generos: { type: Array, default: () => [] },
  evaluaciones: { type: Array, default: () => [] },
  limitaciones: { type: Array, default: () => [] },
  limitacion_texto: { type: Object, default: () => ({}) },
  objetivos_rutina: { type: Array, default: () => [] },
  objetivo_texto: { type: Object, default: () => ({}) },
  objetivo_capsula_texto: { type: Object, default: () => ({}) },
  genero_texto: { type: Object, default: () => ({}) },
  visiones: { type: Array, default: () => [] },
  audiciones: { type: Array, default: () => [] },
  vision_texto: { type: Object, default: () => ({}) },
  audicion_texto: { type: Object, default: () => ({}) },
  val_paciente: { type: Object, default: () => ({}) },
  err_paciente: { type: Object, default: () => ({}) },
  val_sesion: { type: Object, default: () => ({}) },
  err_sesion: { type: Object, default: () => ({}) },
  val_rutina: { type: Object, default: () => ({}) },
  err_rutina: { type: Object, default: () => ({}) },
});

const nombre = computed(() => props.paciente.nombre_completo || "Paciente");
const idP = computed(() => props.paciente.id_paciente);
const descripcion = computed(() => {
  const partes = [];
  const edad = edadTexto(props.paciente.fecha_nacimiento);
  if (edad) partes.push(edad);
  const genero = props.genero_texto[(props.paciente.genero || "").toLowerCase()];
  if (genero) partes.push(genero);
  return partes.join(" · ") || null;
});
const pestanas = computed(() => [
  ["datos", "Datos", null], ["sesiones", "Sesiones", props.sesiones.length],  // pestaña «Rutinas» oculta: todo se trabaja con cápsulas
  ["programa", "Programa", null], ["evolucion", "Evolución", null], ["historial", "Historial", null],
]);
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="nombre" :descripcion="descripcion"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') }, { etiqueta: nombre }]">
      <div class="gt-actions-row">
        <a v-if="!edicion" class="btn btn-outline-secondary" :href="urlFor('pacientes.editar', { id_paciente: idP })"><i class="fa-solid fa-pen" aria-hidden="true"></i> Editar datos</a>
        <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-eliminar-paciente" :data-confirm-title="`¿Eliminar a ${nombre}?`"
                data-confirm-body="La ficha dejará de aparecer en tu lista. Su historial clínico se conserva." :data-confirm-action="urlFor('pacientes.eliminar', { id_paciente: idP })"
                data-confirm-label="Eliminar paciente">Eliminar paciente</button>
      </div>
    </EncabezadoPagina>

    <nav :aria-label="`Secciones de la ficha de ${nombre}`">
      <ul class="gt-tabs">
        <li v-for="[clave, etiqueta, cantidad] in pestanas" :key="clave" class="gt-tabs__item">
          <a class="gt-tabs__link" :href="urlFor('pacientes.ficha', { id_paciente: idP, pestana: clave })" :aria-current="pestana === clave ? 'page' : undefined">{{ etiqueta }}<template v-if="cantidad !== null && !error_carga"> ({{ cantidad }})</template></a>
        </li>
      </ul>
    </nav>

    <FichaDatos v-if="pestana === 'datos'" :paciente="paciente" :nombre="nombre" :edicion="edicion" :genero_texto="genero_texto" :limitacion_texto="limitacion_texto"
                :val_paciente="val_paciente" :err_paciente="err_paciente" :generos="generos" :limitaciones="limitaciones" :visiones="visiones" :audiciones="audiciones"
                :vision_texto="vision_texto" :audicion_texto="audicion_texto" :hoy="hoy" :video_dias="video_dias" />
    <FichaPrograma v-else-if="pestana === 'programa'" :programa="programa" :paciente="paciente" :nombre="nombre" :objetivo_capsula_texto="objetivo_capsula_texto"
                   :val_asignacion="val_asignacion" :err_asignacion="err_asignacion" :acceso_nuevo="acceso_nuevo" />
    <FichaHistorial v-else-if="pestana === 'historial'" :historial="historial" :urls_historial="urls_historial" :nombre="nombre" :id_paciente="idP" />
    <FichaEvolucion v-else-if="pestana === 'evolucion'" :seguimiento="seguimiento" :nombre="nombre" :id_paciente="idP" :val_observacion="val_observacion" :err_observacion="err_observacion" />
    <FichaSesiones v-else-if="pestana === 'sesiones'" :sesiones="sesiones" :nombre="nombre" :id_paciente="idP" :val_sesion="val_sesion" :err_sesion="err_sesion" :evaluaciones="evaluaciones" />
    <FichaRutinas v-else :rutinas="rutinas" :ejercicios_por_rutina="ejercicios_por_rutina" :objetivo_texto="objetivo_texto" :id_paciente="idP" :val_rutina="val_rutina"
                  :err_rutina="err_rutina" :objetivos_rutina="objetivos_rutina" />
  </div>

  <ModalConfirmar id="confirmar-eliminar-paciente" titulo="¿Eliminar paciente?" cuerpo="La ficha dejará de aparecer en tu lista. Su historial clínico se conserva."
                  confirmar-etiqueta="Eliminar paciente" confirmar-estilo="danger" :form-action="urlFor('pacientes.eliminar', { id_paciente: idP })" />
</template>
