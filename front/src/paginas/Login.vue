<!-- Inicio de sesión del profesional y del administrador (reemplaza a views/otros/login.html). -->
<script>
export default { sinAvisos: true };       // los avisos se muestran dentro de la tarjeta, no en la región general
</script>

<script setup>
import { inject } from "vue";
import CampoForm from "../componentes/CampoForm.vue";
import RegionFlash from "../componentes/RegionFlash.vue";
import FiguraPose from "../componentes/FiguraPose.vue";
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
  <div class="gt-login">
    <aside class="gt-login__escena">
      <p class="gt-login__marca">
        <svg class="gt-marca" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
          <path class="gt-marca__hueso" d="M9 24 16 15l8-9M16 15v10" />
          <circle class="gt-marca__art" cx="24" cy="6" r="3.2" />
          <circle class="gt-marca__art gt-marca__art--calida" cx="16" cy="15" r="3.6" />
          <circle class="gt-marca__art" cx="9" cy="24" r="3.2" />
          <circle class="gt-marca__art" cx="16" cy="26" r="2.6" />
        </svg>
        <span>{{ pagina.brand.nombre }}</span>
      </p>
      <FiguraPose class="gt-login__figura" />
      <p class="gt-login__lema">Evaluación automática del ejercicio terapéutico</p>
    </aside>

    <section class="gt-login__panel">
      <div class="gt-login__card">
        <img v-if="pagina.brand.logo" :src="`/static/${pagina.brand.logo}`" :alt="pagina.brand.nombre" class="gt-login__logo mb-3">
        <h1 class="gt-login__titulo">Inicia sesión</h1>
        <p class="gt-text-muted gt-login__bajada">Ingresa con tu usuario y contraseña.</p>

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

        <p class="gt-text-muted gt-login__ayuda">¿No puedes entrar? Contacta a un administrador.</p>
      </div>
    </section>
  </div>
</template>
