<!-- Pestaña «Sesiones» de la ficha: las sesiones registradas y el formulario para registrar una nueva. -->
<script setup>
import { computed } from "vue";
import Chip from "../Chip.vue";
import FormularioSesion from "../FormularioSesion.vue";
import ModalConfirmar from "../ModalConfirmar.vue";
import TablaDatos from "../TablaDatos.vue";
import { fechaDia } from "../../lib/formato.js";
import { urlFor } from "../../lib/rutas.js";

const props = defineProps({
  sesiones: { type: Array, default: () => [] },
  nombre: { type: String, required: true },
  id_paciente: { type: Number, required: true },
  val_sesion: { type: Object, default: () => ({}) },
  err_sesion: { type: Object, default: () => ({}) },
  evaluaciones: { type: Array, default: () => [] },
});
const columnas = [{ clave: "fecha", etiqueta: "Fecha" }, { clave: "objetivo", etiqueta: "Objetivo" }, { clave: "evaluacion", etiqueta: "Evaluación" }, { clave: "comentarios", etiqueta: "Comentarios" }];
const vacio = computed(() => ({
  icono: "fa-solid fa-calendar-days", titulo: "Aún no hay sesiones registradas", nivel: 3,
  texto: `Registra la primera sesión de ${props.nombre} para comenzar el seguimiento.`, accion: { etiqueta: "Registrar sesión", url: "#registrar-sesion" },
}));
</script>

<template>
  <section aria-labelledby="titulo-pestana">
    <div class="gt-section-head">
      <h2 class="gt-section-head__title" id="titulo-pestana">Sesiones</h2>
      <a class="btn btn-primary" href="#registrar-sesion"><i class="fa-solid fa-plus" aria-hidden="true"></i> Registrar sesión</a>
    </div>
    <TablaDatos :columnas="columnas" :filas="sesiones" :caption="`Sesiones de ${nombre}`" :vacio="vacio">
      <template #celda="{ fila, col }">
        <template v-if="col.clave === 'fecha'">{{ fechaDia(fila.fecha) }}</template>
        <template v-else-if="col.clave === 'objetivo'">{{ fila.objetivo || "Sin objetivo" }}</template>
        <template v-else-if="col.clave === 'evaluacion'"><Chip v-if="fila.evaluacion" tipo="evaluacion" :valor="fila.evaluacion" /><span v-else class="gt-text-muted">Sin evaluación</span></template>
        <template v-else-if="col.clave === 'comentarios'">
          <span v-if="!fila.comentarios" class="gt-text-muted">Sin comentarios</span>
          <details v-else-if="fila.comentarios.length > 80" class="gt-more"><summary>{{ fila.comentarios.slice(0, 80) }}… <span class="gt-text-link">ver más</span></summary><p>{{ fila.comentarios }}</p></details>
          <template v-else>{{ fila.comentarios }}</template>
        </template>
      </template>
      <template #acciones="{ fila }">
        <div class="gt-actions-row gt-actions-row--end">
          <a class="btn btn-outline-secondary" :href="urlFor('sesiones.editar', { id_sesion: fila.id })" :aria-label="`Editar sesión del ${fechaDia(fila.fecha, true)}`">Editar</a>
          <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-eliminar-sesion" :data-confirm-title="`¿Eliminar la sesión del ${fechaDia(fila.fecha)}?`"
                  data-confirm-body="Esta acción no se puede deshacer." :data-confirm-action="urlFor('sesiones.eliminar', { id_sesion: fila.id })"
                  data-confirm-label="Eliminar sesión" :aria-label="`Eliminar sesión del ${fechaDia(fila.fecha, true)}`">Eliminar</button>
        </div>
      </template>
    </TablaDatos>

    <div class="gt-card mt-4" id="registrar-sesion">
      <h3 class="gt-section-head__title mb-4">Registrar sesión</h3>
      <FormularioSesion :accion="urlFor('sesiones.nueva', { id_paciente })" :valores="val_sesion" :errores="err_sesion" :evaluaciones="evaluaciones" enviar="Registrar sesión" />
    </div>
  </section>
  <ModalConfirmar id="confirmar-eliminar-sesion" titulo="¿Eliminar la sesión?" cuerpo="Esta acción no se puede deshacer." confirmar-etiqueta="Eliminar sesión" confirmar-estilo="danger" />
</template>
