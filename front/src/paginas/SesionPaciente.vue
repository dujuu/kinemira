<!--
  Pantalla de sesión de la persona mayor (HU-15/HU-16): conduce la cápsula; el recorrido corre en el navegador y avanza solo. La vista es
  VistaSesion.vue y el cableado con el ejecutor y la cámara está en conexiones/sesion.js. Trae su propia cabecera («Ejercicio N de M»).
-->
<script>
export default { cabecera: false };
</script>

<script setup>
import { inject, onMounted, ref } from "vue";
import VistaSesion from "../componentes/VistaSesion.vue";
import { conectarSesion } from "../conexiones/sesion.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  plan: { type: Object, required: true },
  frases: { type: Object, default: () => ({}) },
  voz: { type: Boolean, default: true },
  ayudas: { type: Object, default: () => ({}) },       // perfil sensorial: qué ayudas se encienden (services/perfil_sensorial.py)
});
const pagina = inject("pagina");
const vista = ref(null);
let conexion = null;

onMounted(() => {
  conexion = conectarSesion({
    vista: vista.value, plan: props.plan, frases: props.frases, voz: props.voz, ayudas: props.ayudas,
    urlToken: urlFor("mi.token"), urlPaso: urlFor("mi.paso"), urlGrabacion: urlFor("grabaciones.subir") + "?zona=paciente", csrf: pagina.csrf,
  });
});
</script>

<template>
  <!-- Cada <section data-pantalla> de la vista es UNA pantalla del recorrido; solo se muestra la de la fase en curso. Regla de HU-16: como máximo dos acciones visibles por pantalla, «Detener» incluida. -->
  <div id="sesion" class="px-sesion" :data-ayuda-visual="ayudas.avisos_visuales ? '1' : undefined" :data-texto-grande="ayudas.texto_grande ? '1' : undefined">
    <p v-if="ayudas.acompanante" class="px-mensaje px-mensaje--aviso" role="status">Esta sesión se hace con alguien que acompañe. Quien acompaña puede guiar con las manos mientras el sistema registra.</p>
    <VistaSesion ref="vista" :marca="pagina.brand.nombre" :url-resumen="urlFor('mi.resumen')" :url-inicio="urlFor('mi.inicio')"
                 @accion="(nombre) => conexion && conexion.accion(nombre)" @video-terminado="conexion && conexion.videoTerminado()" />
  </div>
</template>
