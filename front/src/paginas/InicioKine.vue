<!-- Inicio del kinesiólogo (reemplaza a views/kine/kine.html). -->
<script setup>
import { inject } from "vue";
import FiguraPose from "../componentes/FiguraPose.vue";
import { urlFor } from "../lib/rutas.js";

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
        <a class="gt-tile" :href="urlFor('pacientes.listar')">
          <span class="gt-tile__icon" aria-hidden="true"><i class="fa-solid fa-users"></i></span>
          <h2 class="gt-tile__title">Pacientes</h2>
          <p class="gt-tile__text">Consulta tus pacientes, registra sesiones y asígnales cápsulas.</p>
          <span class="gt-tile__go">Ir a pacientes <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></span>
        </a>
      </div>
      <div class="col-12 col-md-6">
        <a class="gt-tile" :href="urlFor('vision.camara')">
          <span class="gt-tile__icon" aria-hidden="true"><i class="fa-solid fa-video"></i></span>
          <h2 class="gt-tile__title">Tiempo real</h2>
          <p class="gt-tile__text">Retroalimentación de ejercicios en tiempo real con la cámara.</p>
          <span class="gt-tile__go">Abrir tiempo real <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></span>
        </a>
      </div>
    </div>
  </div>
</template>
