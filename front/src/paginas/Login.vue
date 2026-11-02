<!-- Inicio de sesión del profesional y del administrador (reemplaza a views/otros/login.html). -->
<script>
export default { sinAvisos: true };       // los avisos se muestran dentro de la tarjeta, no en la región general
</script>

<script setup>
import { inject } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import RegionFlash from "../componentes/RegionFlash.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({
  siguiente: { type: String, default: null },
  username: { type: String, default: "" },
  errores: { type: Object, default: () => ({}) },
  foco_password: { type: Boolean, default: false },
});
const pagina = inject("pagina");
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <div class="gt-card mt-md-5">
      <div class="text-center mb-4">
        <img v-if="pagina.brand.logo" :src="`/static/${pagina.brand.logo}`" :alt="pagina.brand.nombre" class="mb-3 img-fluid">
        <p class="gt-text-muted mb-1">{{ pagina.brand.nombre }}</p>
        <h1 class="h3">Inicia sesión</h1>
        <p class="gt-text-muted mb-0">Ingresa con tu usuario y contraseña.</p>
      </div>

      <RegionFlash :mensajes="pagina.avisos" />

      <form method="post" :action="urlFor('auth.login')">
        <input type="hidden" name="csrf_token" :value="pagina.csrf">
        <input v-if="siguiente" type="hidden" name="next" :value="siguiente">
        <CampoForm nombre="nombreUsuario" etiqueta="Usuario" :valor="username" :error="errores.username" requerido autocomplete="username"
                   :autofocus="!foco_password" :atributos="{ autocapitalize: 'none', spellcheck: 'false' }" />
        <CampoForm nombre="password" etiqueta="Contraseña" tipo="password" :error="errores.password" requerido autocomplete="current-password"
                   mostrar-ocultar :autofocus="foco_password" />
        <button type="submit" class="btn btn-primary btn-lg w-100 mt-3" data-loading-text="Ingresando...">Iniciar sesión</button>
      </form>

      <p class="gt-text-muted text-center mt-4 mb-0">¿No puedes entrar? Contacta a un administrador.</p>
    </div>
  </div>
</template>
