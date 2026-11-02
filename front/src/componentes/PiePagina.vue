<!-- Pie con brand.pie (se omite si no hay). Reemplaza al bloque site_footer de layouts/base.html. -->
<script setup>
import { inject } from "vue";

const { brand } = inject("pagina");
</script>

<template>
  <footer v-if="brand.pie" class="gt-footer gt-on-dark">
    <div class="gt-footer__inner">
      <div>
        <p v-if="brand.pie.titulo" class="gt-footer__title">{{ brand.pie.titulo }}</p>
        <ul class="gt-footer__links">
          <li v-for="enlace in brand.pie.enlaces || []" :key="enlace.url">
            <a class="gt-footer__link" :href="enlace.url" target="_blank" rel="noopener noreferrer">
              <i v-if="enlace.icono" :class="enlace.icono" aria-hidden="true"></i>
              <span>{{ enlace.etiqueta }}<span class="visually-hidden"> (se abre en una pestaña nueva)</span></span>
            </a>
          </li>
        </ul>
      </div>
      <template v-if="brand.pie.logo">
        <a v-if="brand.sitio_url" :href="brand.sitio_url" target="_blank" rel="noopener noreferrer" :aria-label="`${brand.nombre} (se abre en una pestaña nueva)`">
          <img class="gt-footer__logo" :src="`/static/${brand.pie.logo}`" alt="">
        </a>
        <img v-else class="gt-footer__logo" :src="`/static/${brand.pie.logo}`" :alt="brand.nombre">
      </template>
    </div>
  </footer>
</template>
