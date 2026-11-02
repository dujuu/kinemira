<!-- Entrada de la persona mayor con su código (reemplaza a views/paciente/ingreso.html). -->
<script setup>
import { inject } from "vue";
import { urlFor } from "../lib/rutas.js";

defineProps({ error: { type: String, default: null }, escrito: { type: String, default: "" } });
const pagina = inject("pagina");
</script>

<template>
  <section class="px-bienvenida" aria-labelledby="titulo-ingreso">
    <span class="px-insignia" aria-hidden="true"><i class="fa-solid fa-key"></i></span>
    <p class="px-sobretitulo">Te damos la bienvenida</p>
    <h1 class="px-titulo" id="titulo-ingreso">Entrar</h1>
    <p class="px-grande">Escribe el código que te dio tu kinesiólogo.</p>
    <p v-if="error" class="px-mensaje px-mensaje--error" role="alert">{{ error }}</p>
    <form method="post" :action="urlFor('ingreso.formulario')" class="px-campo">
      <input type="hidden" name="csrf_token" :value="pagina.csrf">
      <label class="px-etiqueta" for="codigo">Mi código</label>
      <input class="px-entrada" id="codigo" name="codigo" type="text" :value="escrito" autocomplete="off" autocapitalize="characters" spellcheck="false"
             maxlength="14" required autofocus>
      <div class="px-acciones">
        <button type="submit" class="px-boton">Entrar <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></button>
      </div>
    </form>
  </section>
</template>
