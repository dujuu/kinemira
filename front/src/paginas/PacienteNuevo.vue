<!-- Alta de un paciente (reemplaza a views/kine/CRUDpacientes/formPaciente.html). -->
<script setup>
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FormularioPaciente from "../componentes/FormularioPaciente.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  generos: { type: Array, default: () => [] },
  limitaciones: { type: Array, default: () => [] },
  visiones: { type: Array, default: () => [] },
  audiciones: { type: Array, default: () => [] },
  hoy: { type: String, default: "" },
  video_dias: { type: Number, default: 14 },
});
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <EncabezadoPagina titulo="Nuevo paciente" descripcion="Registra los datos básicos de la persona que atenderás."
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') }, { etiqueta: 'Nuevo paciente' }]" />
    <div class="gt-card">
      <FormularioPaciente :accion="urlFor('pacientes.nuevo')" :valores="valores" :errores="errores" :generos="generos" :limitaciones="limitaciones" :visiones="visiones" :audiciones="audiciones" :hoy="hoy" :video_dias="video_dias"
                          enviar="Registrar paciente" :url-cancelar="urlFor('pacientes.listar')" />
    </div>
  </div>
</template>
