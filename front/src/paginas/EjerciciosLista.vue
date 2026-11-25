<!-- Biblioteca de ejercicios del administrador, con el alta al lado (reemplaza a views/admin/CRUDejercicios/listarEjercicios.html). -->
<script setup>
import { computed } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import FiguraEjercicio from "../componentes/FiguraEjercicio.vue";
import FormularioEjercicio from "../componentes/FormularioEjercicio.vue";
import ModalConfirmar from "../componentes/ModalConfirmar.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  ejercicios: { type: Array, default: () => [] },
  q: { type: String, default: "" },
  categoria: { type: String, default: "" },
  hay_filtros: { type: Boolean, default: false },
  categorias: { type: Object, default: () => ({}) },
  calibrados: { type: Array, default: () => [] },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  opciones_categoria: { type: Array, default: () => [] },
  opciones_unidad: { type: Array, default: () => [] },
  opciones_evaluacion: { type: Array, default: () => [] },
});

const columnas = [
  { clave: "nombre", etiqueta: "Nombre" }, { clave: "demo", etiqueta: "Demostración", ocultarBajo: "md" }, { clave: "tipo", etiqueta: "Categoría" },
  { clave: "dosis", etiqueta: "Dosis habitual", ocultarBajo: "xl" }, { clave: "camara", etiqueta: "Cámara", ocultarBajo: "xl" },
];
const opcionesCategoria = computed(() => [{ valor: "", etiqueta: "Todas" }, ...props.opciones_categoria]);
const vacio = computed(() => ({
  icono: "fa-solid fa-dumbbell",
  titulo: props.hay_filtros ? "No hay ejercicios que coincidan." : "Aún no hay ejercicios.",
  texto: props.hay_filtros ? "Prueba con otra búsqueda o quita los filtros." : "Crea el primero con el formulario.",
}));
const etiquetaCamara = (fila) => `Evaluable por cámara${props.calibrados.includes(fila.tipo_evaluacion) ? "" : " · sin calibrar"}`;
</script>

<template>
  <ModalConfirmar id="confirmar-eliminar-ejercicio" titulo="¿Eliminar ejercicio?" cuerpo="Esta acción no se puede deshacer." confirmar-etiqueta="Eliminar"
                  confirmar-estilo="danger" form-action="" />
  <div class="gt-container">
    <EncabezadoPagina titulo="Ejercicios" descripcion="Biblioteca de ejercicios que se pueden asignar a las rutinas."
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('admin.inicio') }, { etiqueta: 'Ejercicios' }]" />

    <div class="row g-4">
      <div class="col-12 col-xl-4">
        <section class="gt-card" aria-labelledby="titulo-nuevo-ejercicio">
          <h2 class="h5" id="titulo-nuevo-ejercicio">Nuevo ejercicio</h2>
          <FormularioEjercicio :accion="urlFor('ejercicios.listar')" :valores="valores" :errores="errores" :opciones_categoria="opciones_categoria"
                               :opciones_unidad="opciones_unidad" :opciones_evaluacion="opciones_evaluacion" enviar="Crear ejercicio" una-columna />
        </section>
      </div>

      <div class="col-12 col-xl-8">
        <form method="get" :action="urlFor('ejercicios.listar')" class="gt-card mb-4" role="search" aria-label="Buscar y filtrar ejercicios">
          <div class="row g-3 align-items-end">
            <div class="col-12 col-md-7">
              <CampoForm nombre="q" etiqueta="Buscar por nombre" tipo="search" :valor="q" :maxlength="100" autocomplete="off" ayuda="No importan las mayúsculas ni las tildes." />
            </div>
            <div class="col-12 col-md-5"><CampoForm nombre="categoria" etiqueta="Categoría" tipo="select" :valor="categoria" :opciones="opcionesCategoria" /></div>
          </div>
          <div class="d-flex flex-wrap gap-2 mt-3">
            <button type="submit" class="btn btn-primary" data-loading-text="Buscando...">Buscar</button>
            <a v-if="hay_filtros" class="btn btn-outline-secondary" :href="urlFor('ejercicios.listar')">Limpiar filtros</a>
          </div>
        </form>
        <p class="gt-text-muted">{{ ejercicios.length }} ejercicio{{ ejercicios.length === 1 ? "" : "s" }}{{ hay_filtros ? " que coinciden" : " en la biblioteca" }}</p>
        <TablaDatos :columnas="columnas" :filas="ejercicios" caption="Biblioteca de ejercicios" :vacio="vacio">
          <template #celda="{ fila, col }">
            <FiguraEjercicio v-if="col.clave === 'demo'" :tipo="fila.tipo_evaluacion" :nombre="fila.nombre" modo="pares" compacta />
            <strong v-else-if="col.clave === 'nombre'">{{ fila.nombre }}</strong>
            <template v-else-if="col.clave === 'tipo'">{{ categorias[fila.tipo] || "Sin categoría" }}</template>
            <template v-else-if="col.clave === 'dosis'">
              <template v-if="fila.cantidad_base">{{ fila.cantidad_base }} {{ fila.unidad_dosis }}{{ fila.por_lado ? " por lado" : "" }}</template><template v-else>—</template>
            </template>
            <template v-else-if="col.clave === 'camara'">
              <Chip v-if="fila.tipo_evaluacion" tipo="etiqueta" :texto="etiquetaCamara(fila)" icono="fa-solid fa-video" />
              <template v-else>No evaluable por cámara</template>
            </template>
          </template>
          <template #acciones="{ fila }">
            <div class="d-flex flex-wrap gap-2 justify-content-end">
              <a class="btn btn-outline-secondary" :href="urlFor('ejercicios.editar', { id_ejercicio: fila.id })" :aria-label="`Editar ${fila.nombre}`">Editar</a>
              <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-eliminar-ejercicio" :data-confirm-title="`¿Eliminar ${fila.nombre}?`"
                      data-confirm-body="Se quitará de la biblioteca. Esta acción no se puede deshacer."
                      :data-confirm-action="urlFor('ejercicios.eliminar', { id_ejercicio: fila.id })" data-confirm-label="Eliminar" :aria-label="`Eliminar ${fila.nombre}`">Eliminar</button>
            </div>
          </template>
        </TablaDatos>
      </div>
    </div>
  </div>
</template>
