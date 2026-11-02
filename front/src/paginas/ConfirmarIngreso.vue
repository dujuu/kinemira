<!-- Saludo del enlace personal, con UN botón: recién al pulsarlo se inicia la sesión (reemplaza a views/paciente/confirmar.html). -->
<script setup>
import { inject } from "vue";
import { urlFor } from "../lib/rutas.js";

defineProps({ nombre: { type: String, default: "" }, codigo: { type: String, required: true } });
const pagina = inject("pagina");
</script>

<template>
  <section class="px-bienvenida" aria-labelledby="saludo">
    <span class="px-insignia" aria-hidden="true"><i class="fa-solid fa-hand"></i></span>
    <p class="px-sobretitulo">Te damos la bienvenida</p>
    <h1 class="px-titulo" id="saludo">Hola, {{ nombre }}</h1>
    <p class="px-grande">Toca el botón para empezar.</p>
    <form method="post" :action="urlFor('ingreso.enlace', { codigo })" class="px-acciones">
      <input type="hidden" name="csrf_token" :value="pagina.csrf">
      <button type="submit" class="px-boton">Entrar <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></button>
    </form>
  </section>
</template>
