<!-- Edición de una sesión registrada (reemplaza a views/kine/CRUDsesiones/editarSesion.html). -->
<script setup>
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FormularioSesion from "../componentes/FormularioSesion.vue";
import { fechaDia } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

defineProps({
  sesion: { type: Object, required: true },
  paciente: { type: Object, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  evaluaciones: { type: Array, default: () => [] },
  url_ficha: { type: String, required: true },
});
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <EncabezadoPagina titulo="Editar sesión" :descripcion="`Sesión del ${fechaDia(sesion.fecha, true)}.`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') },
                               { etiqueta: paciente.nombre_completo, url: url_ficha }, { etiqueta: 'Editar sesión' }]" />
    <div class="gt-card">
      <FormularioSesion :accion="urlFor('sesiones.editar', { id_sesion: sesion.id })" :valores="valores" :errores="errores" :evaluaciones="evaluaciones"
                        enviar="Guardar cambios" :url-cancelar="url_ficha" />
    </div>
  </div>
</template>
