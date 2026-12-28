<!--
  Evaluación en tiempo real del kinesiólogo (reemplaza a views/kine/cam.html): con `contexto`, evalúa un ejercicio de la rutina de un paciente
  (el servidor fija el ejercicio y firma un token); sin él es el modo libre, que solo prueba la cámara y no guarda nada, salvo que se elija un
  «Paciente (opcional)»: entonces el servidor firma la sesión de ese paciente al pulsar «Iniciar» y el resultado queda en su ficha como
  «presencial» (lib/evaluacion_presencial.js). Vista: VistaEvaluacion.vue; cableado: conexiones/evaluacion.js; dibujo del esqueleto: lib/overlay.js.
-->
<script setup>
import { computed, inject, onMounted, reactive, watch } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import VistaEvaluacion from "../componentes/VistaEvaluacion.vue";
import { conectarEvaluacion } from "../conexiones/evaluacion.js";
import { avisoDePaciente, limpiarResultado } from "../lib/evaluacion_presencial.js";
import { urlFor, urlInicio } from "../lib/rutas.js";
import { tieneFigura } from "../lib/tiene_figura.js";

const props = defineProps({
  contexto: { type: Object, default: null },
  token: { type: String, default: null },
  pacientes: { type: Array, default: () => [] },     // los pacientes activos del kinesiólogo (solo id y nombre), para asignarles la evaluación
  movimientos_en_biblioteca: { type: Array, default: null },     // los movimientos que tienen ejercicio en la biblioteca; null = no se sabe
  frases: { type: Object, default: () => ({}) },
  videos: { type: Object, default: () => ({}) },
});

const pagina = inject("pagina");
const ui = reactive({
  tipo: props.contexto ? props.contexto.tipo : "squat",
  enVivo: false,
  estadoTexto: "Presiona «Iniciar» y permite el acceso a la cámara.",
  contador: 0, unidadCuenta: "repeticiones", angulo: "-", gauge: 0, semaforo: "gris", alertas: [], diagnostico: "",
  activa: false, iniciarDeshabilitado: false, modoOverlay: true, grabando: false, pacienteId: "",
  camaras: [], camaraElegida: "", filtro: true, overlay: true, voz: false,
});
let conexion = null;
watch(() => ui.pacienteId, () => { if (!ui.activa) limpiarResultado(ui); });       // el selector está bloqueado mientras corre la sesión
const aviso = computed(() => avisoDePaciente(props.pacientes, ui.pacienteId));
const migas = computed(() => (props.contexto
  ? [{ etiqueta: "Inicio", url: urlInicio() }, { etiqueta: "Pacientes", url: urlFor("pacientes.listar") },
     { etiqueta: props.contexto.paciente.nombre_completo, url: urlFor("pacientes.ficha", { id_paciente: props.contexto.paciente.id_paciente, pestana: "rutinas" }) },
     { etiqueta: "Ejercicios", url: props.contexto.url_rutina }, { etiqueta: "Evaluar" }]
  : [{ etiqueta: "Inicio", url: urlInicio() }, { etiqueta: "Tiempo real" }]));

onMounted(() => {
  try { if (localStorage.getItem("kinemira.guia_por_voz") === "1") ui.voz = true; } catch (e) { /* sin almacenamiento: la voz queda apagada */ }
  conexion = conectarEvaluacion({ ui, tokenEvaluacion: props.token, pacientes: props.pacientes, frases: props.frases, urlSesion: urlFor("vision.sesion_asignada"),
                                 urlGrabacion: urlFor("grabaciones.subir"), csrf: pagina.csrf });
});
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="contexto ? `Evaluar: ${contexto.ejercicio.nombre}` : 'Retroalimentación en tiempo real'"
                      :descripcion="contexto ? `Paciente: ${contexto.paciente.nombre_completo} · Rutina: ${contexto.rutina.titulo}.` : 'Cuenta las repeticiones y avisa cuando la postura no es la correcta, usando solo la cámara.'"
                      :migas="migas">
      <button class="btn btn-primary" type="button" id="toggleButton" @click="ui.enVivo = !ui.enVivo">{{ ui.enVivo ? (tieneFigura(ui.tipo) ? "Ver demostración" : "Ver video tutorial") : "Ver retroalimentación en vivo" }}</button>
    </EncabezadoPagina>
    <!-- El mismo espacio dice una cosa u otra según haya un paciente elegido: es una región «status» para que el cambio se anuncie. -->
    <div v-if="!contexto" class="gt-text-muted mb-3" id="avisoModoLibre" role="status">
      <p v-if="aviso" class="mb-0">{{ aviso }}. Quedará en su historial como sesión presencial.</p>
      <p v-else-if="pacientes.length" class="mb-0">Modo libre: sirve para probar la cámara, pero no se asocia a ningún paciente ni se guarda.
        Para guardar la evaluación, elige un paciente en «Paciente (opcional)» o abre el ejercicio desde su rutina.</p>
      <p v-else class="mb-0">Modo libre: sirve para probar la cámara, pero no se asocia a ningún paciente ni se guarda.
        Para evaluar a un paciente, abre el ejercicio desde su rutina.</p>
    </div>

    <VistaEvaluacion :ui="ui" :tipo-fijo="Boolean(contexto)" :nombre-fijo="contexto ? contexto.tipo_nombre : ''" :pacientes="contexto ? [] : pacientes" :movimientos="movimientos_en_biblioteca" :videos="videos"
                     @iniciar="conexion && conexion.iniciar()" @detener="conexion && conexion.detener()" @detectar-camaras="conexion && conexion.detectarCamaras()"
                     @cambio-filtro="(v) => conexion && conexion.cambioFiltro(v)" @cambio-voz="(v) => conexion && conexion.cambioVoz(v)"
                     @pantalla-completa="conexion && conexion.alternarPantallaCompleta()" />
  </div>
</template>
