<!-- Sesión supervisada del kinesiólogo (HU-17; reemplaza a views/kine/CRUDcapsulas/sesionSupervisada.html). Vista: VistaSupervision.vue; cableado: conexiones/supervision.js. -->
<script setup>
import { inject, onMounted, ref } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import VistaSupervision from "../componentes/VistaSupervision.vue";
import { conectarSupervision } from "../conexiones/supervision.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({
  paciente: { type: Object, required: true },
  capsula: { type: Object, required: true },
  plan: { type: Object, required: true },
  url_programa: { type: String, required: true },
  frases: { type: Object, default: () => ({}) },
  voz: { type: Boolean, default: true },
});
const pagina = inject("pagina");
const vista = ref(null);
let conexion = null;
const nombrePila = props.paciente.nombre_completo.split(" ")[0];

onMounted(() => {
  const id = { id_paciente: props.paciente.id_paciente };
  conexion = conectarSupervision({
    vista: vista.value, plan: props.plan, frases: props.frases, vozActiva: props.voz, csrf: pagina.csrf,
    urlToken: urlFor("programa.supervisada_token", id), urlPaso: urlFor("programa.supervisada_paso", id), urlVoz: urlFor("programa.voz", id),
  });
});
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina titulo="Sesión supervisada" :descripcion="`${capsula.nombre} · ${paciente.nombre_completo}`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') },
                               { etiqueta: paciente.nombre_completo, url: url_programa }, { etiqueta: 'Sesión supervisada' }]" />
    <div id="supervision">
      <VistaSupervision ref="vista" :plan="plan" :voz-inicial="voz" :nombre-pila="nombrePila"
                        @accion="(nombre) => conexion && conexion.accion(nombre)" @voz="(activa) => conexion && conexion.cambiarVoz(activa)"
                        @video-terminado="conexion && conexion.videoTerminado()" />
    </div>
  </div>
</template>
