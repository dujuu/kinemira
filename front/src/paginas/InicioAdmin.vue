<!-- Inicio del administrador (reemplaza a views/admin/admin.html). -->
<script setup>
import { inject } from "vue";
import FiguraPose from "../componentes/FiguraPose.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({ usuarios_activos: { type: Number, default: null } });
const pagina = inject("pagina");
</script>

<template>
  <div class="gt-container">
    <header class="gt-escena">
      <div class="gt-escena__texto">
        <h1 class="gt-escena__titulo">Hola, {{ pagina.usuario.nombre }}</h1>
        <p class="gt-escena__bajada">Elige una sección para comenzar.</p>
      </div>
      <FiguraPose class="gt-escena__figura" />
    </header>
    <div class="row g-4">
      <div class="col-12 col-md-6">
        <a class="gt-tile" :href="urlFor('usuarios.listar')">
          <span class="gt-tile__icon" aria-hidden="true"><i class="fa-solid fa-user-gear"></i></span>
          <h2 class="gt-tile__title">Usuarios</h2>
          <p class="gt-tile__text">Crea cuentas, restablece contraseñas y desactiva accesos.</p>
          <p v-if="usuarios_activos !== null" class="fw-semibold mb-0">{{ usuarios_activos }} usuario{{ usuarios_activos === 1 ? "" : "s" }} activo{{ usuarios_activos === 1 ? "" : "s" }}</p>
          <span class="gt-tile__go">Ir a usuarios <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></span>
        </a>
      </div>
      <div class="col-12 col-md-6">
        <a class="gt-tile" :href="urlFor('ejercicios.listar')">
          <span class="gt-tile__icon" aria-hidden="true"><i class="fa-solid fa-dumbbell"></i></span>
          <h2 class="gt-tile__title">Ejercicios</h2>
          <p class="gt-tile__text">Administra el catálogo de ejercicios.</p>
          <span class="gt-tile__go">Ver ejercicios <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></span>
        </a>
      </div>
    </div>
  </div>
</template>
