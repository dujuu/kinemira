<!-- Edición de un ejercicio y de las limitaciones para las que no es apto (reemplaza a views/admin/CRUDejercicios/editarEjercicio.html). -->
<script setup>
import { inject } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FiguraEjercicio from "../componentes/FiguraEjercicio.vue";
import FormularioEjercicio from "../componentes/FormularioEjercicio.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({
  ejercicio: { type: Object, required: true },
  limitaciones: { type: Array, default: () => [] },
  marcadas: { type: Object, default: () => ({}) },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  opciones_categoria: { type: Array, default: () => [] },
  opciones_unidad: { type: Array, default: () => [] },
  opciones_evaluacion: { type: Array, default: () => [] },
});
const pagina = inject("pagina");
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <EncabezadoPagina titulo="Editar ejercicio" :descripcion="ejercicio.nombre"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('admin.inicio') }, { etiqueta: 'Ejercicios', url: urlFor('ejercicios.listar') }, { etiqueta: 'Editar ejercicio' }]" />
    <div v-if="valores.tipoEvaluacion || ejercicio.tipo_evaluacion" class="gt-card mb-4" aria-labelledby="titulo-demostracion">
      <h2 class="h5" id="titulo-demostracion">Demostración</h2>
      <p class="gt-text-muted">Así se le muestra el ejercicio a la persona antes de empezar.</p>
      <FiguraEjercicio :tipo="valores.tipoEvaluacion || ejercicio.tipo_evaluacion" :nombre="ejercicio.nombre" />
    </div>
    <div class="gt-card">
      <FormularioEjercicio :accion="urlFor('ejercicios.editar', { id_ejercicio: ejercicio.id })" :valores="valores" :errores="errores"
                           :opciones_categoria="opciones_categoria" :opciones_unidad="opciones_unidad" :opciones_evaluacion="opciones_evaluacion"
                           enviar="Guardar cambios" :url-cancelar="urlFor('ejercicios.listar')" />
    </div>

    <!-- HU-11: lo que se marca aquí lo define el cliente (el kinesiólogo); al incluir este ejercicio para un paciente con esa limitación, el sistema le avisa pero no le impide guardar. -->
    <div class="gt-card mt-4" aria-labelledby="titulo-incompatibilidades">
      <h2 class="h5" id="titulo-incompatibilidades">No apto para…</h2>
      <p class="gt-text-muted">Marca las limitaciones para las que este ejercicio <strong>no es apto</strong>. Esta definición es clínica: debe venir del kinesiólogo del programa. Al incluirlo para un paciente con esa limitación, el sistema avisará, sin impedir guardar.</p>
      <form v-if="limitaciones.length" method="post" :action="urlFor('ejercicios.incompatibilidades', { id_ejercicio: ejercicio.id })">
        <input type="hidden" name="csrf_token" :value="pagina.csrf">
        <div v-for="lim in limitaciones" :key="lim.id" class="mb-3">
          <div class="form-check">
            <input class="form-check-input" type="checkbox" :name="`lim_${lim.id}`" :id="`lim_${lim.id}`" value="1" :checked="lim.id in marcadas">
            <label class="form-check-label" :for="`lim_${lim.id}`">{{ lim.nombre }}</label>
          </div>
          <label class="form-label gt-text-muted mt-1" :for="`motivo_${lim.id}`">Motivo (opcional) para {{ lim.nombre }}</label>
          <input class="form-control" type="text" :id="`motivo_${lim.id}`" :name="`motivo_${lim.id}`" maxlength="200" :value="marcadas[lim.id] || ''" autocomplete="off">
        </div>
        <button type="submit" class="btn btn-primary" data-loading-text="Guardando...">Guardar</button>
      </form>
      <p v-else class="mb-0">No hay limitaciones en el catálogo.</p>
    </div>
  </div>
</template>
