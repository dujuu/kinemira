<!-- Lista de pacientes del kinesiólogo (reemplaza a views/kine/CRUDpacientes/listarPacientes.html). -->
<script setup>
import { computed, inject } from "vue";
import Avatar from "../componentes/Avatar.vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  filas: { type: Array, default: () => [] },
  q: { type: String, default: "" },
  error_carga: { type: Boolean, default: false },
  total: { type: Number, default: 0 },
});
const pagina = inject("pagina");
const columnas = [{ clave: "nombre", etiqueta: "Nombre" }, { clave: "edad", etiqueta: "Edad" }, { clave: "adherencia", etiqueta: "Adherencia" }];
const vacio = computed(() => (props.q
  ? { icono: "fa-solid fa-users", titulo: "No encontramos pacientes con ese nombre", texto: "Revisa la ortografía o prueba con menos letras.",
      accion: { etiqueta: "Limpiar búsqueda", url: urlFor("pacientes.listar") } }
  : { icono: "fa-solid fa-users", titulo: "Aún no tienes pacientes", texto: "Registra a tu primer paciente para comenzar a planificar sesiones.",
      accion: { etiqueta: "Registrar paciente", url: urlFor("pacientes.nuevo") } }));
const textoAdherencia = (a) => (a.estado === "abandono" ? `Sin actividad hace ${a.dias_sin_actividad} días` : null);
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Pacientes" :descripcion="`Personas que atiendes en ${pagina.brand.nombre}.`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes' }]">
      <a class="btn btn-primary" :href="urlFor('pacientes.nuevo')"><i class="fa-solid fa-plus" aria-hidden="true"></i> Nuevo paciente</a>
    </EncabezadoPagina>

    <form method="get" :action="urlFor('pacientes.listar')" class="gt-card mb-4" role="search" aria-label="Buscar pacientes">
      <div class="row g-3 align-items-end">
        <div class="col-12 col-md-8"><CampoForm nombre="q" etiqueta="Buscar por nombre" tipo="search" :valor="q" :maxlength="100" autocomplete="off" /></div>
        <div class="col-12 col-md-4 gt-actions-row">
          <button type="submit" class="btn btn-primary" data-loading-text="Buscando...">Buscar</button>
          <a v-if="q" class="btn btn-outline-secondary" :href="urlFor('pacientes.listar')">Limpiar búsqueda</a>
        </div>
      </div>
    </form>

    <div v-if="error_carga" class="gt-card">
      <p>No pudimos cargar tus pacientes. Intenta de nuevo.</p>
      <a class="btn btn-primary" :href="urlFor('pacientes.listar')">Reintentar</a>
    </div>
    <template v-else>
      <p class="gt-text-muted">Mostrando {{ total }} paciente{{ total === 1 ? "" : "s" }}</p>
      <TablaDatos :columnas="columnas" :filas="filas" caption="Lista de pacientes" :vacio="vacio">
        <template #celda="{ fila, col }">
          <a v-if="col.clave === 'nombre'" class="gt-person-link" :href="urlFor('pacientes.ficha', { id_paciente: fila.id })"><Avatar :nombre="fila.nombre" :tamano="36" /><span>{{ fila.nombre }}</span></a>
          <template v-else-if="col.clave === 'edad'">{{ fila.edad }}</template>
          <template v-else-if="col.clave === 'adherencia'">
            <Chip v-if="fila.adherencia" tipo="adherencia" :valor="fila.adherencia.estado" :texto="textoAdherencia(fila.adherencia)" />
            <span v-else class="gt-text-muted">—</span>
          </template>
        </template>
        <template #acciones="{ fila }">
          <div class="gt-actions-row gt-actions-row--end">
            <a class="btn btn-outline-secondary" :href="urlFor('pacientes.ficha', { id_paciente: fila.id })" :aria-label="`Abrir ficha de ${fila.nombre}`">Abrir ficha</a>
          </div>
        </template>
      </TablaDatos>
    </template>
  </div>
</template>
