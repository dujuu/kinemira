<!-- Cómo le fue hoy a la persona mayor (HU-21): pensada para que la entienda también un familiar; sin ángulos ni porcentajes (reemplaza a views/paciente/resumen.html). -->
<script setup>
import { urlFor } from "../lib/rutas.js";

defineProps({ resumen: { type: Object, required: true } });
</script>

<template>
  <div class="px-bienvenida">
    <span class="px-insignia px-insignia--exito" aria-hidden="true"><i class="fa-solid fa-circle-check"></i></span>
    <h1 class="px-titulo">{{ resumen.titulo }}</h1>
    <p class="px-grande">{{ resumen.hechos }}</p>
  </div>

  <ul v-if="resumen.lineas && resumen.lineas.length" class="px-lista" aria-label="Lo que hiciste hoy">
    <li v-for="(linea, i) in resumen.lineas" :key="i" class="px-paso px-paso--hecho">
      <span class="px-paso__marca" aria-hidden="true"><i class="fa-solid fa-check"></i></span><span class="px-paso__texto">{{ linea }}</span>
    </li>
  </ul>

  <p v-if="resumen.comparacion" class="px-mensaje px-mensaje--exito">{{ resumen.comparacion }}</p>
  <p class="px-grande px-centro">{{ resumen.cierre }}</p>

  <div class="px-acciones"><a class="px-boton" :href="urlFor('mi.inicio')">Volver al inicio</a></div>
</template>
