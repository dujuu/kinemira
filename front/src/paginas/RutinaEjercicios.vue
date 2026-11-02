<!-- Ejercicios de una rutina y biblioteca para agregar más (reemplaza a views/kine/CRUDrutinas/elegirEjercicio.html). -->
<script setup>
import { computed, inject } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  en_rutina: { type: Array, default: () => [] },
  ejercicios: { type: Array, default: () => [] },
  q: { type: String, default: "" },
  categoria: { type: String, default: "" },
  hay_filtros: { type: Boolean, default: false },
  categorias: { type: Object, default: () => ({}) },
  opciones_categoria: { type: Array, default: () => [] },
  rutina: { type: Object, required: true },
  paciente: { type: Object, required: true },
  url_ficha: { type: String, required: true },
});
const pagina = inject("pagina");
const columnas = [{ clave: "nombre", etiqueta: "Ejercicio" }, { clave: "tipo", etiqueta: "Categoría" }, { clave: "grupo_muscular", etiqueta: "Grupo muscular", ocultarBajo: "xl" }];
const opcionesCategoria = computed(() => [{ valor: "", etiqueta: "Todas" }, ...props.opciones_categoria]);
const vacio = computed(() => ({
  icono: "fa-solid fa-dumbbell",
  titulo: props.hay_filtros ? "No hay ejercicios que coincidan" : "Aún no hay ejercicios en la biblioteca",
  texto: props.hay_filtros ? "Prueba con otra búsqueda o quita los filtros." : "Un administrador puede agregarlos desde la sección Ejercicios.",
}));
const nombreDe = (item) => (item.ejercicio && item.ejercicio.nombre) || "Ejercicio eliminado";
const categoriaDe = (item) => props.categorias[item.ejercicio && item.ejercicio.tipo] || "Sin categoría";
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Ejercicios de la rutina" :descripcion="`Rutina: ${rutina.titulo}.`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') },
                               { etiqueta: paciente.nombre_completo, url: url_ficha }, { etiqueta: 'Ejercicios' }]">
      <a class="btn btn-outline-secondary" :href="url_ficha">Volver a rutinas</a>
    </EncabezadoPagina>

    <section class="gt-card mb-4" aria-labelledby="titulo-en-rutina">
      <h2 class="h5" id="titulo-en-rutina">En esta rutina ({{ en_rutina.length }})</h2>
      <ol v-if="en_rutina.length" class="gt-ejercicios-rutina">
        <li v-for="(item, i) in en_rutina" :key="item.id" class="gt-ejercicio-rutina">
          <span class="gt-ejercicio-rutina__pos" aria-hidden="true">{{ i + 1 }}</span>
          <span class="gt-ejercicio-rutina__texto">
            <strong>{{ nombreDe(item) }}</strong>
            <span class="gt-ejercicio-rutina__meta">{{ categoriaDe(item) }}</span>
          </span>
          <span class="gt-actions-row">
            <a v-if="item.ejercicio.tipo_evaluacion" class="btn btn-success" :href="urlFor('rutinas.evaluar', { id_rutina: rutina.id, id_item: item.id })"
               :aria-label="`Evaluar ${nombreDe(item)} con la cámara (posición ${i + 1})`"><i class="fa-solid fa-video" aria-hidden="true"></i> Evaluar</a>
            <span v-else class="gt-text-muted" title="Un administrador puede asociarle un movimiento en la biblioteca de ejercicios.">Sin evaluación por cámara</span>
            <form method="post" :action="urlFor('rutinas.mover_ejercicio', { id_rutina: rutina.id, id_item: item.id })" class="d-inline">
              <input type="hidden" name="csrf_token" :value="pagina.csrf"><input type="hidden" name="direccion" value="arriba">
              <button type="submit" class="btn btn-outline-secondary" :aria-label="`Subir ${nombreDe(item)} (posición ${i + 1})`" :disabled="i === 0">Subir</button>
            </form>
            <form method="post" :action="urlFor('rutinas.mover_ejercicio', { id_rutina: rutina.id, id_item: item.id })" class="d-inline">
              <input type="hidden" name="csrf_token" :value="pagina.csrf"><input type="hidden" name="direccion" value="abajo">
              <button type="submit" class="btn btn-outline-secondary" :aria-label="`Bajar ${nombreDe(item)} (posición ${i + 1})`" :disabled="i === en_rutina.length - 1">Bajar</button>
            </form>
            <form method="post" :action="urlFor('rutinas.quitar_ejercicio', { id_rutina: rutina.id, id_item: item.id })" class="d-inline">
              <input type="hidden" name="csrf_token" :value="pagina.csrf">
              <button type="submit" class="btn btn-outline-danger" :aria-label="`Quitar ${nombreDe(item)} de la rutina (posición ${i + 1})`">Quitar</button>
            </form>
          </span>
        </li>
      </ol>
      <p v-else class="gt-text-muted mb-0">Esta rutina aún no tiene ejercicios. Agrégalos desde la biblioteca de abajo.</p>
    </section>

    <section aria-labelledby="titulo-biblioteca">
      <h2 class="h5" id="titulo-biblioteca">Biblioteca de ejercicios</h2>
      <p class="gt-text-muted">Un ejercicio se puede agregar más de una vez a la misma rutina.</p>
      <form method="get" :action="`${urlFor('rutinas.seleccionar_ejercicio', { id_rutina: rutina.id })}#titulo-biblioteca`" class="gt-card mb-4" role="search" aria-label="Buscar y filtrar ejercicios">
        <div class="row g-3 align-items-end">
          <div class="col-12 col-md-7"><CampoForm nombre="q" etiqueta="Buscar por nombre" tipo="search" :valor="q" :maxlength="100" autocomplete="off" ayuda="No importan las mayúsculas ni las tildes." /></div>
          <div class="col-12 col-md-5"><CampoForm nombre="categoria" etiqueta="Categoría" tipo="select" :valor="categoria" :opciones="opcionesCategoria" /></div>
        </div>
        <div class="d-flex flex-wrap gap-2 mt-3">
          <button type="submit" class="btn btn-primary" data-loading-text="Buscando...">Buscar</button>
          <a v-if="hay_filtros" class="btn btn-outline-secondary" :href="urlFor('rutinas.seleccionar_ejercicio', { id_rutina: rutina.id })">Limpiar filtros</a>
        </div>
      </form>
      <TablaDatos :columnas="columnas" :filas="ejercicios" caption="Biblioteca de ejercicios" :vacio="vacio">
        <template #celda="{ fila, col }">
          <strong v-if="col.clave === 'nombre'">{{ fila.nombre }}</strong>
          <template v-else-if="col.clave === 'tipo'">{{ categorias[fila.tipo] || "Sin categoría" }}</template>
          <template v-else-if="col.clave === 'grupo_muscular'">{{ fila.grupo_muscular || "—" }}</template>
        </template>
        <template #acciones="{ fila }">
          <div class="d-flex justify-content-end">
            <form method="post" :action="urlFor('rutinas.agregar_ejercicio', { id_rutina: rutina.id })" class="d-inline">
              <input type="hidden" name="csrf_token" :value="pagina.csrf"><input type="hidden" name="fkIdEjercicio" :value="fila.id">
              <button type="submit" class="btn btn-primary" :aria-label="`Agregar ${fila.nombre} a la rutina`">Agregar</button>
            </form>
          </div>
        </template>
      </TablaDatos>
    </section>
  </div>
</template>
