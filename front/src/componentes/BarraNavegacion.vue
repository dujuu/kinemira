<!--
  Navbar única, parametrizada por rol (reemplaza a components/navbar.html). Lee de lo global de la página: usuario, nav (ítems
  {etiqueta, titulo, icono, url, activo} calculados por el servidor según el rol y la ruta) y brand. Escritorio/tablet (>= 768 px):
  ítems en la barra + menú de usuario (patrón disclosure de Bootstrap). Móvil: botón «Menú» + avatar. «Cerrar sesión» es un POST con CSRF.
-->
<script setup>
import { computed, inject } from "vue";
import Avatar from "./Avatar.vue";
import Chip from "./Chip.vue";
import { urlFor } from "../lib/rutas.js";

const pagina = inject("pagina");
const nombre = computed(() => pagina.usuario.nombre);
const rol = computed(() => pagina.usuario.rol);
const rolEtiqueta = computed(() => (rol.value === "Administrador" ? "Administrador" : "Kinesiólogo"));
const perfilUrl = computed(() => urlFor("perfil.ver"));
const salirUrl = computed(() => urlFor("auth.logout"));
const inicioUrl = computed(() => (pagina.nav.length ? pagina.nav[0].url : "/"));
</script>

<template>
  <nav class="navbar navbar-expand-md gt-navbar" aria-label="Principal">
    <div class="container-fluid gt-navbar__inner">
      <a class="gt-navbar__brand" :href="inicioUrl" :aria-label="`${pagina.brand.nombre}: ir al inicio`">
        <img v-if="pagina.brand.logo" class="gt-navbar__logo" :src="`/static/${pagina.brand.logo}`" alt="">
        <svg v-else class="gt-marca" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
          <path class="gt-marca__hueso" d="M9 24 16 15l8-9M16 15v10" />
          <circle class="gt-marca__art" cx="24" cy="6" r="3.2" />
          <circle class="gt-marca__art gt-marca__art--calida" cx="16" cy="15" r="3.6" />
          <circle class="gt-marca__art" cx="9" cy="24" r="3.2" />
          <circle class="gt-marca__art" cx="16" cy="26" r="2.6" />
        </svg>
        <span class="gt-navbar__nombre" :class="pagina.brand.logo ? 'd-none d-lg-inline' : undefined">{{ pagina.brand.nombre }}</span>
      </a>

      <span class="d-md-none ms-auto"><Avatar :nombre="nombre" :tamano="36" /></span>
      <button class="gt-navbar__toggler d-md-none" type="button" data-bs-toggle="collapse" data-bs-target="#gt-nav-collapse"
              aria-controls="gt-nav-collapse" aria-expanded="false">
        <i class="fa-solid fa-bars" aria-hidden="true"></i><span>Menú</span>
      </button>

      <div class="collapse navbar-collapse" id="gt-nav-collapse" data-nav-collapse>
        <ul class="navbar-nav me-auto gt-navbar__list">
          <li v-for="item in pagina.nav" :key="item.url" class="nav-item">
            <a :class="['gt-navbar__link', { 'is-active': item.activo }]" :href="item.url" :title="item.titulo !== item.etiqueta ? item.titulo : undefined"
               :aria-current="item.activo ? 'page' : undefined">
              <i :class="item.icono" aria-hidden="true"></i><span>{{ item.etiqueta }}</span>
            </a>
          </li>
        </ul>

        <!-- Menú de usuario: escritorio y tablet -->
        <div class="dropdown d-none d-md-block">
          <button class="gt-user-trigger" type="button" data-bs-toggle="dropdown" aria-expanded="false" :aria-label="`Menú de usuario: ${nombre}, ${rolEtiqueta}`">
            <Avatar :nombre="nombre" :tamano="36" />
            <span class="gt-user-trigger__name d-none d-lg-inline" :title="nombre">{{ nombre }}</span>
            <i class="fa-solid fa-chevron-down" aria-hidden="true"></i>
          </button>
          <div class="dropdown-menu dropdown-menu-end gt-user-menu">
            <div class="gt-user-menu__header">
              <span class="gt-user-menu__name">{{ nombre }}</span>
              <Chip tipo="rol" :valor="rol" />
            </div>
            <div class="dropdown-divider"></div>
            <template v-if="perfilUrl !== '#'">
              <a class="dropdown-item" :href="perfilUrl"><i class="fa-solid fa-user" aria-hidden="true"></i>Mi perfil</a>
              <div class="dropdown-divider"></div>
            </template>
            <form method="post" :action="salirUrl">
              <input type="hidden" name="csrf_token" :value="pagina.csrf">
              <button class="dropdown-item" type="submit"><i class="fa-solid fa-right-from-bracket" aria-hidden="true"></i>Cerrar sesión</button>
            </form>
          </div>
        </div>

        <!-- Bloque de usuario integrado al menú plegable: móvil -->
        <div class="gt-user-block d-md-none">
          <div class="gt-user-block__who">
            <span class="gt-user-menu__name">{{ nombre }}</span>
            <Chip tipo="rol" :valor="rol" />
          </div>
          <a v-if="perfilUrl !== '#'" class="gt-user-block__item" :href="perfilUrl"><i class="fa-solid fa-user" aria-hidden="true"></i>Mi perfil</a>
          <form method="post" :action="salirUrl">
            <input type="hidden" name="csrf_token" :value="pagina.csrf">
            <button class="gt-user-block__item" type="submit"><i class="fa-solid fa-right-from-bracket" aria-hidden="true"></i>Cerrar sesión</button>
          </form>
        </div>
      </div>
    </div>
  </nav>
</template>
