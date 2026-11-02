<!-- Edición de los datos de una rutina (reemplaza a views/kine/CRUDrutinas/editarRutina.html). -->
<script setup>
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FormularioRutina from "../componentes/FormularioRutina.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({
  rutina: { type: Object, required: true },
  paciente: { type: Object, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  objetivos_rutina: { type: Array, default: () => [] },
  url_ficha: { type: String, required: true },
});
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <EncabezadoPagina titulo="Editar rutina" :descripcion="rutina.titulo"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') },
                               { etiqueta: paciente.nombre_completo, url: url_ficha }, { etiqueta: 'Editar rutina' }]" />
    <div class="gt-card">
      <p class="gt-text-muted">Los ejercicios de la rutina y su orden se cambian desde
        <a :href="urlFor('rutinas.seleccionar_ejercicio', { id_rutina: rutina.id })">Ejercicios</a>.
        Editar la rutina no cambia las sesiones ni los resultados ya registrados.</p>
      <FormularioRutina :accion="urlFor('rutinas.editar', { id_rutina: rutina.id })" enviar="Guardar cambios" carga="Guardando..." :url-cancelar="url_ficha"
                        :valores="valores" :errores="errores" :objetivos_rutina="objetivos_rutina" />
    </div>
  </div>
</template>
