<!-- Error en las pantallas de la persona mayor: sin número de error ni palabras técnicas; dice qué pasó y qué hacer. -->
<script setup>
defineProps({
  icono: { type: String, required: true },
  titulo_error: { type: String, required: true },
  texto: { type: String, required: true },
  etiqueta_boton: { type: String, required: true },
  inicio_url: { type: String, required: true },
});
</script>

<template>
  <section class="px-bienvenida" aria-labelledby="titulo-error">
    <span class="px-insignia px-insignia--aviso" aria-hidden="true"><i :class="icono"></i></span>
    <h1 class="px-titulo" id="titulo-error">{{ titulo_error }}</h1>
    <p class="px-grande">{{ texto }}</p>
    <div class="px-acciones">
      <a class="px-boton" :href="inicio_url">{{ etiqueta_boton }}</a>
    </div>
  </section>
</template>
