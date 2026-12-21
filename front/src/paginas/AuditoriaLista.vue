<!-- Auditoría de accesos del administrador (reemplaza a views/admin/auditoria/listarAuditoria.html). -->
<script setup>
import { computed } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import Paginacion from "../componentes/Paginacion.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { fechaHora } from "../lib/formato.js";
import { hayRuta, urlFor } from "../lib/rutas.js";

const props = defineProps({
  error_carga: { type: Boolean, default: false },
  filas: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  p: { type: Object, required: true },
  usuarios: { type: Array, default: () => [] },
  opciones_resultado: { type: Array, default: () => [] },
  url_limpiar: { type: String, default: "#" },
  pagina: { type: Number, default: 1 },
  paginas_total: { type: Number, default: 1 },
  url_anterior: { type: String, default: null },
  url_siguiente: { type: String, default: null },
});

const columnas = [
  { clave: "ocurrido_en", etiqueta: "Fecha y hora" }, { clave: "usuario", etiqueta: "Usuario" }, { clave: "accion", etiqueta: "Acción" },
  { clave: "paciente", etiqueta: "Paciente" }, { clave: "resultado", etiqueta: "Resultado" }, { clave: "ip", etiqueta: "Dirección IP", ocultarBajo: "xl" },
];
const opcionesUsuario = computed(() => [{ valor: "", etiqueta: "Todos" }, ...props.usuarios]);
const vacio = computed(() => ({
  icono: "fa-solid fa-clipboard-list",
  titulo: props.p.hay_filtros ? "No hay eventos que coincidan" : "Aún no hay eventos registrados",
  texto: props.p.hay_filtros ? "Prueba con otros filtros." : undefined,
  accion: props.p.hay_filtros ? { etiqueta: "Limpiar filtros", url: props.url_limpiar } : undefined,
}));
const iconoResultado = (r) => (r === "ok" ? "fa-solid fa-circle-check" : r === "error" ? "fa-solid fa-triangle-exclamation" : "fa-solid fa-ban");
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Auditoría de accesos"
                      descripcion="Quién accedió a qué y cuándo. Los registros no se pueden modificar ni borrar desde la aplicación." />

    <form method="get" :action="urlFor('auditoria.listar')" class="gt-card mb-4" role="search" aria-label="Filtrar la auditoría">
      <div class="row g-3 align-items-end">
        <div class="col-12 col-md-4">
          <CampoForm nombre="usuario" etiqueta="Usuario" tipo="select" :valor="p.usuario ? String(p.usuario) : ''" :opciones="opcionesUsuario" />
        </div>
        <div class="col-6 col-md-2"><CampoForm nombre="paciente" etiqueta="N.º de paciente" tipo="number" :valor="p.paciente" inputmode="numeric" /></div>
        <div class="col-6 col-md-3"><CampoForm nombre="resultado" etiqueta="Resultado" tipo="select" :valor="p.resultado" :opciones="opciones_resultado" /></div>
        <div class="col-6 col-md-3"><CampoForm nombre="desde" etiqueta="Desde" tipo="date" :valor="p.desde || ''" /></div>
        <div class="col-6 col-md-3"><CampoForm nombre="hasta" etiqueta="Hasta" tipo="date" :valor="p.hasta || ''" /></div>
      </div>
      <div class="d-flex flex-wrap gap-2 mt-3">
        <button type="submit" class="btn btn-primary" data-loading-text="Buscando...">Filtrar</button>
        <a v-if="p.hay_filtros" class="btn btn-outline-secondary" :href="url_limpiar">Limpiar filtros</a>
      </div>
    </form>

    <div v-if="error_carga" class="gt-card">
      <p>No pudimos cargar la auditoría. Intenta de nuevo.</p>
      <a class="btn btn-primary" :href="urlFor('auditoria.listar')">Reintentar</a>
    </div>
    <template v-else>
      <p class="gt-text-muted">Mostrando {{ filas.length }} de {{ total }} evento{{ total === 1 ? "" : "s" }}</p>
      <TablaDatos :columnas="columnas" :filas="filas" caption="Registro de auditoría" :vacio="vacio">
        <template #celda="{ fila, col }">
          <template v-if="col.clave === 'ocurrido_en'">{{ fechaHora(fila.ocurrido_en) }}</template>
          <template v-else-if="col.clave === 'usuario'">{{ fila.usuario }}<template v-if="fila.rol"> <span class="gt-text-muted">· {{ fila.rol }}</span></template></template>
          <template v-else-if="col.clave === 'accion'">{{ fila.accion }}</template>
          <template v-else-if="col.clave === 'paciente'">
            <a v-if="fila.paciente_id && hayRuta('pacientes.ficha')" :href="urlFor('pacientes.ficha', { id_paciente: fila.paciente_id })">Paciente n.º {{ fila.paciente_id }}</a><template v-else-if="fila.paciente_id">Paciente n.º {{ fila.paciente_id }}</template><template v-else>—</template>
          </template>
          <template v-else-if="col.clave === 'resultado'">
            <Chip tipo="etiqueta" :texto="fila.resultado_texto" :icono="iconoResultado(fila.resultado)" /> <span class="gt-text-muted">({{ fila.estado_http }})</span>
          </template>
          <template v-else-if="col.clave === 'ip'">{{ fila.ip }}</template>
        </template>
      </TablaDatos>
      <Paginacion :pagina="pagina" :paginas-total="paginas_total" :url-anterior="url_anterior" :url-siguiente="url_siguiente" etiqueta="Paginación de la auditoría" />
    </template>
  </div>
</template>
