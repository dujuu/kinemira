<!--
  Chip de rol / estado / evaluación / adherencia / etiqueta. Siempre icono + texto, no interactivo.
  Reemplaza al macro components/chip.html. Valores desconocidos se muestran como chip neutro con el valor como texto.
  tipo: 'rol' | 'estado' | 'evaluacion' | 'adherencia' | 'nivel' | 'etiqueta'. valor: texto, o true/false para el estado.
-->
<script setup>
import { computed } from "vue";

const props = defineProps({
  tipo: { type: String, required: true },
  valor: { type: [String, Boolean, Number], default: null },
  texto: { type: String, default: null },
  icono: { type: String, default: null },
});

const CHIPS = {
  rol: {
    administrador: { texto: "Administrador", icono: "fa-solid fa-user-shield", clase: "gt-chip--rol-admin" },
    kinesiologo: { texto: "Kinesiólogo", icono: "fa-solid fa-user-doctor", clase: "gt-chip--rol-kine" },
  },
  estado: {
    activo: { texto: "Activo", icono: "fa-solid fa-circle-check", clase: "gt-chip--activo" },
    inactivo: { texto: "Inactivo", icono: "fa-solid fa-circle-pause", clase: "gt-chip--inactivo" },
    propio: { texto: "Tú", icono: "fa-solid fa-user", clase: "gt-chip--propio" },
  },
  evaluacion: {
    "no logrado": { texto: "No logrado", icono: "fa-solid fa-circle-xmark", clase: "gt-chip--danger" },
    "medianamente logrado": { texto: "Medianamente logrado", icono: "fa-solid fa-circle-half-stroke", clase: "gt-chip--warning" },
    "cumple las expectativas": { texto: "Cumple las expectativas", icono: "fa-solid fa-circle-check", clase: "gt-chip--success" },
  },
  adherencia: {
    al_dia: { texto: "Al día", icono: "fa-solid fa-circle-check", clase: "gt-chip--success" },
    abandono: { texto: "Sin actividad reciente", icono: "fa-solid fa-triangle-exclamation", clase: "gt-chip--danger" },
    aun_sin_actividad: { texto: "Aún no ha entrenado", icono: "fa-solid fa-hourglass-half", clase: "gt-chip--neutral" },
    aun_no_empieza: { texto: "El plan aún no empieza", icono: "fa-regular fa-calendar", clase: "gt-chip--neutral" },
    sin_plan: { texto: "Sin cápsula vigente", icono: "fa-solid fa-minus", clase: "gt-chip--neutral" },
  },
  nivel: {
    atencion: { texto: "Atención", icono: "fa-solid fa-triangle-exclamation", clase: "gt-chip--danger" },
    revisar: { texto: "Revisar", icono: "fa-solid fa-eye", clase: "gt-chip--warning" },
    al_dia: { texto: "Al día", icono: "fa-solid fa-circle-check", clase: "gt-chip--success" },
    sin_datos: { texto: "Sin datos", icono: "fa-solid fa-minus", clase: "gt-chip--neutral" },
  },
};

const definicion = computed(() => {
  const v = props.valor;
  const clave = v === true ? "activo" : v === false ? "inactivo" : (v !== null && v !== undefined ? String(v).trim().toLowerCase() : "");
  return (CHIPS[props.tipo] || {})[clave] || null;
});
const clase = computed(() => (definicion.value ? definicion.value.clase : "gt-chip--neutral"));
const etiqueta = computed(() => props.texto || (definicion.value ? definicion.value.texto : (props.valor ?? "")));
const icono = computed(() => props.icono || (definicion.value ? definicion.value.icono : null));
</script>

<template>
  <span :class="['gt-chip', clase]"><i v-if="icono" :class="icono" aria-hidden="true"></i><span>{{ etiqueta }}</span></span>
</template>
