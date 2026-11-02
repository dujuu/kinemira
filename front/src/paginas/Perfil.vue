<!-- Mi perfil: datos propios y cambio de contraseña (reemplaza a views/perfil/perfil.html). -->
<script setup>
import { inject } from "vue";
import Avatar from "../componentes/Avatar.vue";
import CampoForm from "../componentes/CampoForm.vue";
import Chip from "../componentes/Chip.vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import { fechaCorta, fechaHora } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

defineProps({
  usuario: { type: Object, required: true },
  nombre: { type: String, default: "" },
  errores_nombre: { type: Object, default: () => ({}) },
  errores_password: { type: Object, default: () => ({}) },
});
const pagina = inject("pagina");
const requisitos = [
  "Al menos 8 caracteres", "Al menos una letra y un número", "Distinta de la contraseña actual",
  "No contiene tu nombre de usuario", "Coincide con la repetición",
];
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Mi perfil" descripcion="Administra los datos de tu cuenta." />
    <div class="row g-4">
      <div class="col-12 col-xl-4">
        <section class="gt-card" aria-labelledby="titulo-cuenta">
          <h2 class="h5" id="titulo-cuenta">Datos de la cuenta</h2>
          <div class="d-flex align-items-center gap-3 my-3">
            <Avatar :nombre="usuario.nombre_completo" :tamano="64" />
            <div>
              <p class="fw-semibold mb-1">{{ usuario.nombre_completo }}</p>
              <div class="d-flex flex-wrap gap-2"><Chip tipo="rol" :valor="usuario.rol" /> <Chip tipo="estado" :valor="usuario.activo !== false" /></div>
            </div>
          </div>
          <dl class="row mb-2">
            <dt class="col-sm-5">Usuario</dt>
            <dd class="col-sm-7">{{ usuario.username }}</dd>
            <dt class="col-sm-5">Rol</dt>
            <dd class="col-sm-7"><Chip tipo="rol" :valor="usuario.rol" /></dd>
            <dt class="col-sm-5">Estado</dt>
            <dd class="col-sm-7"><Chip tipo="estado" :valor="usuario.activo !== false" /></dd>
            <dt class="col-sm-5">Cuenta creada</dt>
            <dd class="col-sm-7">{{ fechaCorta(usuario.creado_en) }}</dd>
            <dt class="col-sm-5">Último acceso</dt>
            <dd class="col-sm-7">{{ fechaHora(usuario.ultimo_acceso) }}</dd>
          </dl>
          <p class="gt-text-muted mb-0">El usuario y el rol los gestiona un administrador.</p>
        </section>
      </div>

      <div class="col-12 col-xl-8">
        <section class="gt-card mb-4" aria-labelledby="titulo-nombre">
          <h2 class="h5" id="titulo-nombre">Nombre</h2>
          <form method="post" :action="urlFor('perfil.ver')">
            <input type="hidden" name="csrf_token" :value="pagina.csrf">
            <p class="gt-text-muted">Los campos con * son obligatorios.</p>
            <CampoForm nombre="nombre_completo" etiqueta="Nombre completo" :valor="nombre" :error="errores_nombre.nombre_completo" requerido
                       autocomplete="name" :maxlength="100" />
            <button type="submit" class="btn btn-primary mt-2" data-loading-text="Guardando...">Guardar cambios</button>
          </form>
        </section>

        <section class="gt-card" aria-labelledby="titulo-password">
          <h2 class="h5" id="titulo-password">Cambiar contraseña</h2>
          <p class="gt-text-muted">Por seguridad, ingresa tu contraseña actual para elegir una nueva.</p>
          <form method="post" :action="urlFor('perfil.cambiar_password')">
            <input type="hidden" name="csrf_token" :value="pagina.csrf">
            <p class="gt-text-muted">Los campos con * son obligatorios.</p>
            <CampoForm nombre="password_actual" etiqueta="Contraseña actual" tipo="password" :error="errores_password.password_actual" requerido
                       autocomplete="current-password" mostrar-ocultar />
            <CampoForm nombre="password_nueva" etiqueta="Nueva contraseña" tipo="password" :error="errores_password.password_nueva" requerido
                       autocomplete="new-password" mostrar-ocultar describe-con="requisitos-titulo requisitos-lista" />
            <div class="mb-3">
              <p class="fw-semibold mb-1" id="requisitos-titulo">Tu nueva contraseña debe cumplir:</p>
              <ul class="list-unstyled mb-0" id="requisitos-lista" role="list" aria-labelledby="requisitos-titulo">
                <li v-for="r in requisitos" :key="r"><i class="fa-regular fa-circle" aria-hidden="true"></i> {{ r }}</li>
              </ul>
            </div>
            <CampoForm nombre="password_repite" etiqueta="Repite la nueva contraseña" tipo="password" :error="errores_password.password_repite" requerido
                       autocomplete="new-password" mostrar-ocultar />
            <button type="submit" class="btn btn-primary mt-2" data-loading-text="Cambiando...">Cambiar contraseña</button>
          </form>
        </section>
      </div>
    </div>
  </div>
</template>
