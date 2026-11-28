<!--
  El video de un ejercicio (lo ve solo el kinesiólogo del paciente): reproductor, ejercicio, paciente, fecha, duración y el día en que se
  elimina. El archivo viene de la propia aplicación (nunca de una dirección pública) y no tiene sonido. El servidor entrega solo lo que se
  muestra: el id para armar las direcciones y los textos ya resueltos.
-->
<script setup>
import { computed } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import { fechaHora } from "../lib/formato.js";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({ grabacion: { type: Object, required: true } });
const urlHistorial = computed(() => urlFor("pacientes.ficha", { id_paciente: props.grabacion.id_paciente, pestana: "historial" }));
const urlFicha = computed(() => urlFor("pacientes.ficha", { id_paciente: props.grabacion.id_paciente }));
</script>

<template>
  <div class="gt-container gt-container--narrow">
    <EncabezadoPagina :titulo="`Video: ${grabacion.ejercicio}`" :descripcion="`${grabacion.paciente} · ${fechaHora(grabacion.creado_en)}`"
                      :migas="[{ etiqueta: 'Inicio', url: urlFor('kine.inicio') }, { etiqueta: 'Pacientes', url: urlFor('pacientes.listar') },
                               { etiqueta: grabacion.paciente, url: urlFicha }, { etiqueta: 'Historial', url: urlHistorial }, { etiqueta: 'Video' }]" />
    <section class="gt-card" aria-labelledby="titulo-reproductor">
      <h2 class="visually-hidden" id="titulo-reproductor">Reproductor del video</h2>
      <video class="gt-video" controls playsinline preload="metadata" :src="urlFor('grabaciones.archivo', { id_grabacion: grabacion.id })"
             :aria-label="`Video del ejercicio ${grabacion.ejercicio} de ${grabacion.paciente}, sin sonido`">
        Tu navegador no puede mostrar este video. Puedes descargarlo con el botón de abajo.
      </video>

      <div class="alert gt-alert gt-alert--info mb-4" role="note">
        <i class="fa-solid fa-hourglass-half gt-alert__icon" aria-hidden="true"></i>
        <div class="gt-alert__body"><strong class="gt-alert__title">Este video se elimina el {{ grabacion.elimina }}</strong>
          Los videos se borran solos a los pocos días. Si quieres conservarlo para tu trabajo, descárgalo antes.</div>
      </div>

      <dl class="gt-dl">
        <dt>Ejercicio</dt><dd>{{ grabacion.ejercicio }}</dd>
        <dt>Paciente</dt><dd>{{ grabacion.paciente }}</dd>
        <dt>Cuándo se hizo</dt><dd>{{ fechaHora(grabacion.creado_en) }}</dd>
        <dt v-if="grabacion.duracion">Duración</dt><dd v-if="grabacion.duracion">{{ grabacion.duracion }}</dd>
        <dt>Sonido</dt><dd>Sin sonido: solo se grabó la imagen.</dd>
        <dt>Quién lo ve</dt><dd>Solo tú, como kinesiólogo de {{ grabacion.paciente }}. Cada vez que lo ves o lo descargas queda anotado en el registro de accesos.</dd>
      </dl>

      <div class="gt-actions-row mt-4">
        <a class="btn btn-primary" :href="urlFor('grabaciones.descargar', { id_grabacion: grabacion.id })"><i class="fa-solid fa-download" aria-hidden="true"></i> Descargar el video</a>
        <a class="btn btn-outline-secondary" :href="urlHistorial">Volver al historial</a>
      </div>
    </section>
  </div>
</template>
