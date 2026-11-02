<!-- Inicio del kinesiólogo (reemplaza a views/kine/kine.html). -->
<script setup>
import { inject } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import { urlFor } from "../lib/rutas.js";

const pagina = inject("pagina");
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="`Hola, ${pagina.usuario.nombre}`" descripcion="Elige una sección para comenzar." />
    <div class="row g-4">
      <div class="col-12 col-md-6">
        <div class="gt-card h-100">
          <h2 class="h4"><i class="fa-solid fa-users" aria-hidden="true"></i> Pacientes</h2>
          <p class="gt-text-muted">Consulta tus pacientes, registra sesiones y crea rutinas.</p>
          <a class="btn btn-primary" :href="urlFor('pacientes.listar')">Ir a pacientes</a>
        </div>
      </div>
      <div class="col-12 col-md-6">
        <div class="gt-card h-100">
          <h2 class="h4"><i class="fa-solid fa-video" aria-hidden="true"></i> Tiempo real</h2>
          <p class="gt-text-muted">Retroalimentación de ejercicios en tiempo real con la cámara.</p>
          <a class="btn btn-primary" :href="urlFor('vision.camara')">Abrir tiempo real</a>
        </div>
      </div>
    </div>
  </div>
</template>
