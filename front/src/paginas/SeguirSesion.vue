<!-- Entrada con una sesión ya abierta en el aparato: en una tableta compartida hay que preguntar quién es antes de seguir. -->
<script setup>
import { inject } from "vue";
import { urlFor } from "../lib/rutas.js";

defineProps({ nombre: { type: String, default: "" } });
const pagina = inject("pagina");
</script>

<template>
  <section class="px-bienvenida" aria-labelledby="pregunta">
    <span class="px-insignia" aria-hidden="true"><i class="fa-solid fa-hand"></i></span>
    <h1 class="px-titulo" id="pregunta">¿Eres {{ nombre }}?</h1>
    <p class="px-grande">Este aparato quedó abierto con ese nombre.</p>
    <div class="px-acciones">
      <a class="px-boton" :href="urlFor('mi.inicio')">Sí, seguir <i class="fa-solid fa-arrow-right" aria-hidden="true"></i></a>
      <form method="post" :action="urlFor('mi.salir')" class="px-acciones">
        <input type="hidden" name="csrf_token" :value="pagina.csrf">
        <button type="submit" class="px-boton px-boton--secundario">Soy otra persona</button>
      </form>
    </div>
  </section>
</template>
