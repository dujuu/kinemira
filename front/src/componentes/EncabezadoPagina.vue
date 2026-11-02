<!--
  Encabezado de página: migas opcionales, h1, descripción y acciones (slot por defecto, a la derecha desde 768 px).
  Reemplaza al macro components/page_header.html. migas: [{etiqueta, url}]; la última no lleva url.
-->
<script setup>
defineProps({
  titulo: { type: String, required: true },
  descripcion: { type: String, default: null },
  migas: { type: Array, default: null },
});
</script>

<template>
  <header class="gt-page-header">
    <div class="gt-page-header__text">
      <nav v-if="migas && migas.length" class="gt-breadcrumb" aria-label="Ruta de navegación">
        <ol class="breadcrumb">
          <template v-for="(miga, i) in migas" :key="i">
            <li v-if="miga.url && i < migas.length - 1" class="breadcrumb-item"><a :href="miga.url">{{ miga.etiqueta }}</a></li>
            <li v-else class="breadcrumb-item active" aria-current="page">{{ miga.etiqueta }}</li>
          </template>
        </ol>
      </nav>
      <h1 class="gt-page-header__title">{{ titulo }}</h1>
      <p v-if="descripcion" class="gt-page-header__desc">{{ descripcion }}</p>
    </div>
    <div v-if="$slots.default" class="gt-page-header__actions"><slot /></div>
  </header>
</template>
