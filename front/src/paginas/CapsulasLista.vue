<!-- Lista de cápsulas del kinesiólogo (reemplaza a views/kine/CRUDcapsulas/listarCapsulas.html). -->
<script setup>
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FormularioPost from "../componentes/FormularioPost.vue";
import ModalConfirmar from "../componentes/ModalConfirmar.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { fechaCorta } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

defineProps({ filas: { type: Array, default: () => [] }, error_carga: { type: Boolean, default: false } });
const columnas = [{ clave: "nombre", etiqueta: "Nombre" }, { clave: "objetivo", etiqueta: "Objetivo", ocultarBajo: "xl" }, { clave: "ejercicios", etiqueta: "Ejercicios" },
  { clave: "duracion", etiqueta: "Duración estimada" }, { clave: "modificado_en", etiqueta: "Modificada", ocultarBajo: "xl" }];
const vacio = { icono: "fa-solid fa-capsules", titulo: "Aún no tienes cápsulas", texto: "Arma la primera con ejercicios del Programa de Ejercicios de Otago.",
  accion: { etiqueta: "Nueva cápsula", url: urlFor("capsulas.nueva") } };
// Eliminar se permite siempre: si hay pacientes con la cápsula, se les retira y se avisa antes de confirmar.
function cuerpoEliminar(fila) {
  if (!fila.en_uso) return "Esta acción no se puede deshacer.";
  const n = fila.en_uso;
  return `La usa${n === 1 ? "" : "n"} ${n} paciente${n === 1 ? "" : "s"}: dejará${n === 1 ? "" : "n"} de verla de inmediato, aunque estén en medio de una sesión. Sus resultados anteriores se conservan.`;
}
</script>

<template>
  <ModalConfirmar id="confirmar-eliminar-capsula" titulo="¿Eliminar la cápsula?" cuerpo="Esta acción no se puede deshacer." confirmar-etiqueta="Eliminar cápsula"
                  confirmar-estilo="danger" form-action="" />
  <div class="gt-container">
    <EncabezadoPagina titulo="Cápsulas de entrenamiento" descripcion="Secuencias de ejercicios con series, repeticiones y descansos. Solo tú ves las tuyas."
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Cápsulas' }]">
      <a class="btn btn-primary" :href="urlFor('capsulas.nueva')"><i class="fa-solid fa-plus" aria-hidden="true"></i> Nueva cápsula</a>
    </EncabezadoPagina>

    <div v-if="error_carga" class="gt-card">
      <p>No pudimos cargar tus cápsulas. Intenta de nuevo.</p>
      <a class="btn btn-primary" :href="urlFor('capsulas.listar')">Reintentar</a>
    </div>
    <template v-else>
      <p class="gt-text-muted">{{ filas.length }} cápsula{{ filas.length === 1 ? "" : "s" }}</p>
      <TablaDatos :columnas="columnas" :filas="filas" caption="Mis cápsulas" :vacio="vacio">
        <template #celda="{ fila, col }">
          <a v-if="col.clave === 'nombre'" :href="urlFor('capsulas.editar', { id_capsula: fila.id })"><strong>{{ fila.nombre }}</strong></a>
          <template v-else-if="col.clave === 'objetivo'">{{ fila.objetivo }}</template>
          <template v-else-if="col.clave === 'ejercicios'">{{ fila.ejercicios }}</template>
          <template v-else-if="col.clave === 'duracion'">{{ fila.duracion }}</template>
          <template v-else-if="col.clave === 'modificado_en'">{{ fechaCorta(fila.modificado_en) }}</template>
        </template>
        <template #acciones="{ fila }">
          <div class="d-flex flex-wrap gap-2 justify-content-end">
            <a class="btn btn-outline-secondary" :href="urlFor('capsulas.editar', { id_capsula: fila.id })" :aria-label="`Editar ${fila.nombre}`">Editar</a>
            <FormularioPost :action="urlFor('capsulas.duplicar', { id_capsula: fila.id })" class="d-inline">
              <button type="submit" class="btn btn-outline-secondary" :aria-label="`Duplicar ${fila.nombre}`">Duplicar</button>
            </FormularioPost>
            <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-eliminar-capsula" :data-confirm-title="`¿Eliminar ${fila.nombre}?`"
                    :data-confirm-body="cuerpoEliminar(fila)" :data-confirm-action="urlFor('capsulas.eliminar', { id_capsula: fila.id })"
                    data-confirm-label="Eliminar cápsula" :aria-label="`Eliminar ${fila.nombre}`">Eliminar</button>
          </div>
        </template>
      </TablaDatos>
    </template>
  </div>
</template>
