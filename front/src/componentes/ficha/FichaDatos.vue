<!-- Pestaña «Datos» de la ficha (reemplaza a la rama de datos de fichaPaciente.html): los datos del paciente o su edición. -->
<script setup>
import Avatar from "../Avatar.vue";
import FormularioPaciente from "../FormularioPaciente.vue";
import { decimalEs, edadTexto, fechaDia, fechaHora } from "../../lib/formato.js";
import { urlFor } from "../../lib/rutas.js";

defineProps({
  paciente: { type: Object, required: true },
  nombre: { type: String, required: true },
  edicion: { type: Boolean, default: false },
  genero_texto: { type: Object, default: () => ({}) },
  limitacion_texto: { type: Object, default: () => ({}) },
  val_paciente: { type: Object, default: () => ({}) },
  err_paciente: { type: Object, default: () => ({}) },
  generos: { type: Array, default: () => [] },
  limitaciones: { type: Array, default: () => [] },
  visiones: { type: Array, default: () => [] },
  audiciones: { type: Array, default: () => [] },
  vision_texto: { type: Object, default: () => ({}) },
  audicion_texto: { type: Object, default: () => ({}) },
  hoy: { type: String, default: "" },
  video_dias: { type: Number, default: 14 },
});
const medida = (valor, unidad, vacio) => { const t = decimalEs(valor, ""); return t ? `${t} ${unidad}` : vacio; };
</script>

<template>
  <section class="gt-card" aria-labelledby="titulo-pestana">
    <template v-if="edicion">
      <h2 class="gt-section-head__title mb-4" id="titulo-pestana">Editar datos de {{ nombre }}</h2>
      <FormularioPaciente :accion="urlFor('pacientes.editar', { id_paciente: paciente.id_paciente })" :valores="val_paciente" :errores="err_paciente"
                          :generos="generos" :limitaciones="limitaciones" :visiones="visiones" :audiciones="audiciones" :hoy="hoy" :video_dias="video_dias" enviar="Guardar cambios"
                          :url-cancelar="urlFor('pacientes.ficha', { id_paciente: paciente.id_paciente })" />
    </template>
    <template v-else>
      <div class="gt-summary">
        <Avatar :nombre="nombre" :tamano="64" />
        <h2 class="gt-section-head__title" id="titulo-pestana">Datos del paciente</h2>
      </div>
      <dl class="gt-dl">
        <dt>Nombre completo</dt><dd>{{ nombre }}</dd>
        <dt>Fecha de nacimiento</dt>
        <dd>{{ fechaDia(paciente.fecha_nacimiento, false, "No registrada") }}<template v-if="edadTexto(paciente.fecha_nacimiento)"> ({{ edadTexto(paciente.fecha_nacimiento) }})</template></dd>
        <dt>Género</dt><dd>{{ genero_texto[(paciente.genero || "").toLowerCase()] || "No registrado" }}</dd>
        <dt>Limitación física</dt><dd>{{ limitacion_texto[String(paciente.fk_id_limitacion)] || "No registrada" }}</dd>
        <dt>Visión</dt><dd>{{ vision_texto[paciente.vision] || vision_texto.normal }}</dd>
        <dt>Audición</dt><dd>{{ audicion_texto[paciente.audicion] || audicion_texto.normal }}</dd>
        <dt>Peso</dt><dd>{{ medida(paciente.peso, "kg", "No registrado") }}</dd>
        <dt>Estatura</dt><dd>{{ medida(paciente.estatura, "m", "No registrada") }}</dd>
        <dt>Video de sus ejercicios</dt>
        <dd><template v-if="paciente.autoriza_video">Autorizado<template v-if="paciente.autoriza_video_en"> desde el {{ fechaHora(paciente.autoriza_video_en) }}</template> (se borra a los {{ video_dias }} días)</template><template v-else>No autorizado</template></dd>
      </dl>
    </template>
  </section>
</template>
