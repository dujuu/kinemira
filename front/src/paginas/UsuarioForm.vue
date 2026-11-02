<!-- Alta y edición de un usuario (reemplaza a views/admin/usuarios/formUsuario.html). modo: 'nuevo' | 'editar'. -->
<script setup>
import { computed, inject } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import ModalesUsuario from "../componentes/ModalesUsuario.vue";
import { fechaCorta, fechaHora } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  modo: { type: String, required: true },
  valores: { type: Object, default: () => ({}) },
  errores: { type: Object, default: () => ({}) },
  usuario: { type: Object, default: null },
  es_propio: { type: Boolean, default: false },
  es_ultimo_admin: { type: Boolean, default: false },
  rol_bloqueado: { type: Boolean, default: false },
  opciones_rol: { type: Array, default: () => [] },
});
const pagina = inject("pagina");
const esAlta = computed(() => props.modo === "nuevo");
const accion = computed(() => (esAlta.value ? urlFor("usuarios.nuevo") : urlFor("usuarios.editar", { id_usuario: props.usuario.id })));
const hayErrores = computed(() => Object.keys(props.errores || {}).length > 0);
const activo = computed(() => props.usuario && props.usuario.activo !== false);
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="esAlta ? 'Nuevo usuario' : 'Editar usuario'"
                      :descripcion="esAlta ? 'Crea una cuenta de acceso para personal de la institución.' : valores.nombre_completo"
                      :migas="[{ etiqueta: 'Usuarios', url: urlFor('usuarios.listar') }, { etiqueta: esAlta ? 'Nuevo usuario' : 'Editar usuario' }]">
      <a class="btn btn-outline-secondary" :href="urlFor('usuarios.listar')">Volver a usuarios</a>
    </EncabezadoPagina>

    <div class="row g-4">
      <div :class="['col-12', { 'col-lg-8': !esAlta }]">
        <section class="gt-card" :aria-label="esAlta ? 'Datos del nuevo usuario' : 'Datos del usuario'">
          <form method="post" :action="accion">
            <input type="hidden" name="csrf_token" :value="pagina.csrf">
            <p class="gt-text-muted">Los campos con * son obligatorios.</p>
            <CampoForm nombre="nombre_completo" etiqueta="Nombre completo" :valor="valores.nombre_completo" :error="errores.nombre_completo" requerido
                       autocomplete="off" :maxlength="100" :autofocus="!hayErrores" />
            <CampoForm v-if="esAlta" nombre="username" etiqueta="Usuario" :valor="valores.username" :error="errores.username" requerido autocomplete="off"
                       :maxlength="30" ayuda="Solo minúsculas, números, punto y guion bajo. Entre 3 y 30 caracteres."
                       :atributos="{ autocapitalize: 'none', spellcheck: 'false' }" />
            <CampoForm v-else nombre="username" etiqueta="Usuario" :valor="valores.username" solo-lectura ayuda="El usuario no se puede cambiar." />
            <CampoForm nombre="rol" etiqueta="Rol" tipo="radio-group" :valor="valores.rol" :error="errores.rol" requerido :opciones="opciones_rol"
                       :deshabilitado="rol_bloqueado" />
            <p v-if="!esAlta && rol_bloqueado" class="gt-text-muted">Eres el único administrador activo. Asigna otro administrador antes de cambiar el rol.</p>
            <p v-if="esAlta" class="gt-text-muted">Se generará una contraseña temporal que verás una sola vez al crear la cuenta.</p>
            <div class="d-flex flex-column flex-sm-row gap-2 mt-3">
              <button type="submit" class="btn btn-primary" :data-loading-text="esAlta ? 'Creando...' : 'Guardando...'">{{ esAlta ? "Crear usuario" : "Guardar cambios" }}</button>
              <a class="btn btn-outline-secondary" :href="urlFor('usuarios.listar')">Cancelar</a>
            </div>
          </form>
        </section>
      </div>

      <div v-if="!esAlta" class="col-12 col-lg-4">
        <section class="gt-card" aria-labelledby="titulo-acceso">
          <h2 class="h5" id="titulo-acceso">Acceso</h2>
          <dl class="row mb-3">
            <dt class="col-sm-5">Estado</dt>
            <dd class="col-sm-7"><Chip tipo="estado" :valor="activo" /><template v-if="es_propio"> <Chip tipo="estado" valor="propio" /></template></dd>
            <dt class="col-sm-5">Creada</dt>
            <dd class="col-sm-7">{{ fechaCorta(usuario.creado_en) }}</dd>
            <dt class="col-sm-5">Último acceso</dt>
            <dd class="col-sm-7">{{ fechaHora(usuario.ultimo_acceso) }}</dd>
          </dl>
          <div class="d-grid gap-2">
            <template v-if="es_propio">
              <p class="gt-text-muted mb-0">Para cambiar tu contraseña ve a <a :href="urlFor('perfil.ver')">Mi perfil</a>.</p>
              <p class="gt-text-muted mb-0">No puedes desactivar tu propia cuenta.</p>
            </template>
            <template v-else>
              <button type="button" class="btn btn-outline-secondary" data-confirm-target="#confirmar-restablecer"
                      :data-confirm-title="`¿Restablecer la contraseña de ${usuario.nombre_completo}?`"
                      data-confirm-body="Se creará una contraseña temporal y la actual dejará de funcionar. Se mostrará una sola vez."
                      :data-confirm-action="urlFor('usuarios.restablecer', { id_usuario: usuario.id })" data-confirm-label="Restablecer">Restablecer contraseña</button>
              <button v-if="activo" type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-desactivar"
                      :data-confirm-title="`¿Desactivar a ${usuario.nombre_completo}?`"
                      :data-confirm-body="`${usuario.nombre_completo} no podrá iniciar sesión. Sus pacientes y sesiones se conservan. Puedes reactivar la cuenta cuando quieras.`"
                      :data-confirm-action="urlFor('usuarios.desactivar', { id_usuario: usuario.id })" data-confirm-label="Desactivar">Desactivar usuario</button>
              <button v-else type="button" class="btn btn-outline-primary" data-confirm-target="#confirmar-reactivar"
                      :data-confirm-title="`¿Reactivar a ${usuario.nombre_completo}?`"
                      :data-confirm-body="`${usuario.nombre_completo} podrá volver a iniciar sesión con su contraseña actual.`"
                      :data-confirm-action="urlFor('usuarios.reactivar', { id_usuario: usuario.id })" data-confirm-label="Reactivar">Reactivar usuario</button>
            </template>
          </div>
        </section>
      </div>
    </div>
  </div>
  <ModalesUsuario v-if="!esAlta" />
</template>
