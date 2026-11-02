<!-- Inicio del administrador (reemplaza a views/admin/admin.html). -->
<script setup>
import { inject } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import { urlFor } from "../lib/rutas.js";

defineProps({ usuarios_activos: { type: Number, default: null } });
const pagina = inject("pagina");
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="`Hola, ${pagina.usuario.nombre}`" descripcion="Elige una sección para comenzar." />
    <div class="row g-4">
      <div class="col-12 col-md-6">
        <div class="gt-card h-100">
          <h2 class="h4"><i class="fa-solid fa-user-gear" aria-hidden="true"></i> Usuarios</h2>
          <p class="gt-text-muted">Crea cuentas, restablece contraseñas y desactiva accesos.</p>
          <p v-if="usuarios_activos !== null" class="fw-semibold">{{ usuarios_activos }} usuario{{ usuarios_activos === 1 ? "" : "s" }} activo{{ usuarios_activos === 1 ? "" : "s" }}</p>
          <a class="btn btn-primary" :href="urlFor('usuarios.listar')">Ir a usuarios</a>
        </div>
      </div>
      <div class="col-12 col-md-6">
        <div class="gt-card h-100">
          <h2 class="h4"><i class="fa-solid fa-dumbbell" aria-hidden="true"></i> Ejercicios</h2>
          <p class="gt-text-muted">Administra el catálogo de ejercicios.</p>
          <a class="btn btn-primary" :href="urlFor('ejercicios.listar')">Ver ejercicios</a>
        </div>
      </div>
    </div>
  </div>
</template>
