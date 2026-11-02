<!-- Listado de usuarios del administrador (reemplaza a views/admin/usuarios/listarUsuarios.html). -->
<script setup>
import { computed } from "vue";
import Avatar from "../componentes/Avatar.vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import ModalesUsuario from "../componentes/ModalesUsuario.vue";
import ModalResultado from "../componentes/ModalResultado.vue";
import Paginacion from "../componentes/Paginacion.vue";
import TablaDatos from "../componentes/TablaDatos.vue";
import { fechaHora } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  filas: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  q: { type: String, default: "" },
  rol: { type: String, default: "" },
  estado: { type: String, default: "" },
  orden: { type: Object, default: null },
  hay_filtros: { type: Boolean, default: false },
  url_orden_nombre: { type: String, default: "#" },
  url_orden_ultimo: { type: String, default: "#" },
  url_limpiar: { type: String, default: "#" },
  pagina: { type: Number, default: 1 },
  paginas_total: { type: Number, default: 1 },
  paginas: { type: Array, default: () => [] },
  url_anterior: { type: String, default: null },
  url_siguiente: { type: String, default: null },
  error_carga: { type: Boolean, default: false },
  clave_temporal: { type: String, default: null },
  usuario_clave: { type: String, default: null },
});

const opcionesRol = [{ valor: "", etiqueta: "Todos" }, { valor: "kinesiologo", etiqueta: "Kinesiólogo" }, { valor: "administrador", etiqueta: "Administrador" }];
const opcionesEstado = [{ valor: "", etiqueta: "Todos" }, { valor: "activo", etiqueta: "Activo" }, { valor: "inactivo", etiqueta: "Inactivo" }];
const columnas = computed(() => [
  { clave: "nombre", etiqueta: "Nombre", ordenable: true, urlOrden: props.url_orden_nombre },
  { clave: "username", etiqueta: "Usuario" },
  { clave: "rol", etiqueta: "Rol", ocultarBajo: "xl" },
  { clave: "estado", etiqueta: "Estado", ocultarBajo: "xl" },
  { clave: "ultimo_acceso", etiqueta: "Último acceso", ordenable: true, urlOrden: props.url_orden_ultimo, ocultarBajo: "xl" },
]);
const vacio = computed(() => (props.hay_filtros
  ? { icono: "fa-solid fa-user-slash", titulo: "No hay usuarios que coincidan", texto: "Prueba con otra búsqueda o quita los filtros.",
      accion: { etiqueta: "Limpiar filtros", url: props.url_limpiar } }
  : { icono: "fa-solid fa-user-slash", titulo: "Aún no hay usuarios.", accion: { etiqueta: "Crear usuario", url: urlFor("usuarios.nuevo") } }));
const plural = (n) => (n === 1 ? "" : "s");
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Usuarios" descripcion="Gestiona las cuentas de acceso al sistema.">
      <a class="btn btn-primary" :href="urlFor('usuarios.nuevo')"><i class="fa-solid fa-plus" aria-hidden="true"></i> Nuevo usuario</a>
    </EncabezadoPagina>

    <form method="get" :action="urlFor('usuarios.listar')" class="gt-card mb-4" role="search" aria-label="Buscar y filtrar usuarios">
      <div class="row g-3 align-items-end">
        <div class="col-12 col-md-6">
          <CampoForm nombre="q" etiqueta="Buscar por nombre o usuario" tipo="search" :valor="q" :maxlength="100" autocomplete="off" />
        </div>
        <div class="col-6 col-md-3"><CampoForm nombre="rol" etiqueta="Rol" tipo="select" :valor="rol" :opciones="opcionesRol" /></div>
        <div class="col-6 col-md-3"><CampoForm nombre="estado" etiqueta="Estado" tipo="select" :valor="estado" :opciones="opcionesEstado" /></div>
      </div>
      <div class="d-flex flex-wrap gap-2 mt-3">
        <button type="submit" class="btn btn-primary" data-loading-text="Buscando...">Buscar</button>
        <a v-if="hay_filtros" class="btn btn-outline-secondary" :href="url_limpiar">Limpiar filtros</a>
      </div>
    </form>

    <div v-if="error_carga" class="gt-card">
      <p>No pudimos cargar los usuarios. Intenta de nuevo.</p>
      <a class="btn btn-primary" :href="urlFor('usuarios.listar')">Reintentar</a>
    </div>
    <template v-else>
      <p class="gt-text-muted">Mostrando {{ filas.length }} de {{ total }} usuario{{ plural(total) }}</p>

      <TablaDatos :columnas="columnas" :filas="filas" caption="Lista de usuarios" :orden="orden" :vacio="vacio">
        <template #celda="{ fila, col }">
          <span v-if="col.clave === 'nombre'" class="d-inline-flex align-items-center gap-2">
            <Avatar :nombre="fila.nombre" :tamano="36" /><span>{{ fila.nombre }}</span><template v-if="fila.es_propio"> <Chip tipo="estado" valor="propio" /></template>
          </span>
          <template v-else-if="col.clave === 'username'">{{ fila.username }}</template>
          <Chip v-else-if="col.clave === 'rol'" tipo="rol" :valor="fila.rol" />
          <Chip v-else-if="col.clave === 'estado'" tipo="estado" :valor="fila.activo" />
          <template v-else-if="col.clave === 'ultimo_acceso'">{{ fechaHora(fila.ultimo_acceso) }}</template>
        </template>
        <template #acciones="{ fila }">
          <div class="d-flex flex-wrap gap-2 justify-content-end">
            <a class="btn btn-outline-secondary" :href="urlFor('usuarios.editar', { id_usuario: fila.id })" :aria-label="`Editar a ${fila.nombre}`">Editar</a>
            <span v-if="fila.es_propio" class="gt-text-muted align-self-center">No puedes desactivar tu propia cuenta.</span>
            <template v-else>
              <button type="button" class="btn btn-outline-secondary" data-confirm-target="#confirmar-restablecer"
                      :data-confirm-title="`¿Restablecer la contraseña de ${fila.nombre}?`"
                      data-confirm-body="Se creará una contraseña temporal y la actual dejará de funcionar. Se mostrará una sola vez."
                      :data-confirm-action="urlFor('usuarios.restablecer', { id_usuario: fila.id })" data-confirm-label="Restablecer"
                      :aria-label="`Restablecer contraseña de ${fila.nombre}`">Restablecer contraseña</button>
              <button v-if="fila.activo" type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-desactivar"
                      :data-confirm-title="`¿Desactivar a ${fila.nombre}?`"
                      :data-confirm-body="`${fila.nombre} no podrá iniciar sesión. Sus pacientes y sesiones se conservan. Puedes reactivar la cuenta cuando quieras.`"
                      :data-confirm-action="urlFor('usuarios.desactivar', { id_usuario: fila.id })" data-confirm-label="Desactivar"
                      :aria-label="`Desactivar a ${fila.nombre}`">Desactivar</button>
              <button v-else type="button" class="btn btn-outline-primary" data-confirm-target="#confirmar-reactivar"
                      :data-confirm-title="`¿Reactivar a ${fila.nombre}?`"
                      :data-confirm-body="`${fila.nombre} podrá volver a iniciar sesión con su contraseña actual.`"
                      :data-confirm-action="urlFor('usuarios.reactivar', { id_usuario: fila.id })" data-confirm-label="Reactivar"
                      :aria-label="`Reactivar a ${fila.nombre}`">Reactivar</button>
            </template>
          </div>
        </template>
      </TablaDatos>

      <Paginacion :pagina="pagina" :paginas-total="paginas_total" :url-anterior="url_anterior" :url-siguiente="url_siguiente"
                  etiqueta="Paginación de usuarios" :paginas="paginas" />
    </template>
  </div>

  <ModalesUsuario />
  <ModalResultado v-if="clave_temporal" id="clave-temporal" titulo="Contraseña temporal creada" :valor="clave_temporal"
                  valor-etiqueta="Contraseña temporal" cerrar-etiqueta="Ya la copié, cerrar">
    <p>Entrégasela a {{ usuario_clave }}. Esta es la única vez que podrás verla.</p>
    <p>La persona deberá cambiarla al iniciar sesión.</p>
  </ModalResultado>
</template>
