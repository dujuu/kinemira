<!--
  Evaluación en tiempo real del kinesiólogo (reemplaza a views/kine/cam.html): con `contexto`, evalúa un ejercicio de la rutina de un paciente
  (el servidor fija el ejercicio y firma un token); sin él es el modo libre, que no se asocia a nadie. Vista: VistaEvaluacion.vue; cableado:
  conexiones/evaluacion.js; dibujo del esqueleto: lib/overlay.js.
-->
<script setup>
import { computed, inject, onMounted, reactive } from "vue";
import EncabezadoPagina from "../componentes/EncabezadoPagina.vue";
import VistaEvaluacion from "../componentes/VistaEvaluacion.vue";
import { conectarEvaluacion } from "../conexiones/evaluacion.js";
import { urlFor } from "../lib/rutas.js";
import { tieneFigura } from "../lib/tiene_figura.js";

const props = defineProps({
  contexto: { type: Object, default: null },
  token: { type: String, default: null },
  frases: { type: Object, default: () => ({}) },
  videos: { type: Object, default: () => ({}) },
});

const pagina = inject("pagina");
const ui = reactive({
  tipo: props.contexto ? props.contexto.tipo : "squat",
  enVivo: false,
  estadoTexto: "Presiona «Iniciar» y permite el acceso a la cámara.",
  contador: 0, unidadCuenta: "repeticiones", angulo: "-", gauge: 0, semaforo: "gris", alertas: [], diagnostico: "",
  activa: false, iniciarDeshabilitado: false, modoOverlay: true, grabando: false,
  camaras: [], camaraElegida: "", filtro: true, overlay: true, voz: false,
});
let conexion = null;
const migas = computed(() => (props.contexto
  ? [{ etiqueta: "Inicio", url: urlFor("kine.inicio") }, { etiqueta: "Pacientes", url: urlFor("pacientes.listar") },
     { etiqueta: props.contexto.paciente.nombre_completo, url: urlFor("pacientes.ficha", { id_paciente: props.contexto.paciente.id_paciente, pestana: "rutinas" }) },
     { etiqueta: "Ejercicios", url: props.contexto.url_rutina }, { etiqueta: "Evaluar" }]
  : [{ etiqueta: "Inicio", url: urlFor("kine.inicio") }, { etiqueta: "Tiempo real" }]));

onMounted(() => {
  try { if (localStorage.getItem("kinemira.guia_por_voz") === "1") ui.voz = true; } catch (e) { /* sin almacenamiento: la voz queda apagada */ }
  conexion = conectarEvaluacion({ ui, tokenEvaluacion: props.token, frases: props.frases, urlGrabacion: urlFor("grabaciones.subir"), csrf: pagina.csrf });
});
</script>

<template>
  <div class="gt-container">
    <EncabezadoPagina :titulo="contexto ? `Evaluar: ${contexto.ejercicio.nombre}` : 'Retroalimentación en tiempo real'"
                      :descripcion="contexto ? `Paciente: ${contexto.paciente.nombre_completo} · Rutina: ${contexto.rutina.titulo}.` : 'Cuenta las repeticiones y avisa cuando la postura no es la correcta, usando solo la cámara.'"
                      :migas="migas">
      <button class="btn btn-primary" type="button" id="toggleButton" @click="ui.enVivo = !ui.enVivo">{{ ui.enVivo ? (tieneFigura(ui.tipo) ? "Ver demostración" : "Ver video tutorial") : "Ver retroalimentación en vivo" }}</button>
    </EncabezadoPagina>
    <p v-if="!contexto" class="gt-text-muted" role="note">Modo libre: sirve para probar la cámara, pero no se asocia a ningún paciente ni se guarda.
      Para evaluar a un paciente, abre el ejercicio desde su rutina.</p>

    <VistaEvaluacion :ui="ui" :tipo-fijo="Boolean(contexto)" :nombre-fijo="contexto ? contexto.tipo_nombre : ''" :videos="videos"
                     @iniciar="conexion && conexion.iniciar()" @detener="conexion && conexion.detener()" @detectar-camaras="conexion && conexion.detectarCamaras()"
                     @cambio-filtro="(v) => conexion && conexion.cambioFiltro(v)" @cambio-voz="(v) => conexion && conexion.cambioVoz(v)"
                     @pantalla-completa="conexion && conexion.alternarPantallaCompleta()" />
  </div>
</template>
