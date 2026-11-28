<!--
  Demostración de un ejercicio: un esqueleto de palitos que hace el movimiento en bucle (pose de inicio → pose de llegada), con la
  silla, el escalón o la flecha de dirección cuando el ejercicio los pide. Los datos están en lib/figuras.json (uno por clave de
  `tipo_evaluacion`, los mismos 23 ejercicios que mide el motor de visión) y el dibujo en lib/figura.js; los estilos, en static/css/figura.css (la CSP no admite <style>).

  modo «animada»: una figura que se mueve. Con «reducir movimiento» (o modo «pares») se muestran las dos poses quietas, una al
  lado de la otra, para que no haya nada que se mueva solo. Sin datos para el ejercicio no dibuja nada.
-->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import datos from "../lib/figuras.json";
import { ALTO, ANCHO, SUELO, centrado, decorado, enBucle, poseEntre, trazos } from "../lib/figura.js";

const props = defineProps({
  tipo: { type: String, default: null },
  nombre: { type: String, default: "" },
  modo: { type: String, default: "animada" },     // «animada» | «pares»
  compacta: { type: Boolean, default: false },    // sin rótulo ni vista: para listas
});

const figura = computed(() => (props.tipo && datos[props.tipo]) || null);
const reducido = ref(false);
const ms = ref(0);
let cuadro = 0, inicio = 0;

const pares = computed(() => props.modo === "pares" || reducido.value);
const dx = computed(() => (figura.value ? centrado(figura.value) : 0));
const adornos = computed(() => (figura.value ? decorado(figura.value, dx.value) : null));

const escenas = computed(() => {
  const f = figura.value;
  if (!f) return [];
  const dibujar = (i, t) => trazos(f.vista, poseEntre(f, i, t), dx.value);
  if (pares.value) return f.poses.slice(0, 2).map((_, i) => ({ tr: dibujar(i, 0), n: i + 1 }));
  const { i, t } = enBucle(f, ms.value);
  return [{ tr: dibujar(i, t), n: 0 }];
});

// Índice del rótulo que toca ahora. Se dibujan todos, uno encima del otro, y solo se ve el actual: así el pie de la figura
// mide siempre lo que mide el rótulo más largo y los botones de debajo no saltan cada vez que cambia el texto.
const rotuloActual = computed(() => {
  const f = figura.value;
  if (!f || !f.rotulos) return -1;
  return enBucle(f, ms.value).rotulo;
});
const vista = computed(() => (figura.value && figura.value.vista === "frente" ? "Se ve de frente" : "Se ve de lado"));
const descripcion = computed(() => {
  const f = figura.value;
  if (!f) return "";
  const r = f.rotulos || [];
  return `Demostración${props.nombre ? ` de ${props.nombre}` : ""}: ${r.slice(0, 2).join(", luego ")}.`;
});

function girar(t) {
  if (!inicio) inicio = t;
  ms.value = t - inicio;
  cuadro = requestAnimationFrame(girar);
}

let consulta = null;
function alCambiarMovimiento(e) {
  reducido.value = e.matches;
  cancelAnimationFrame(cuadro);
  if (!e.matches && props.modo === "animada") cuadro = requestAnimationFrame(girar);
}

onMounted(() => {
  consulta = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  reducido.value = Boolean(consulta && consulta.matches);
  if (consulta && consulta.addEventListener) consulta.addEventListener("change", alCambiarMovimiento);
  if (!reducido.value && props.modo === "animada") cuadro = requestAnimationFrame(girar);
});
onBeforeUnmount(() => {
  cancelAnimationFrame(cuadro);
  if (consulta && consulta.removeEventListener) consulta.removeEventListener("change", alCambiarMovimiento);
});
</script>

<template>
  <figure v-if="figura" class="fe" :class="{ 'fe--compacta': compacta, 'fe--pares': pares }" :data-figura="tipo">
    <div class="fe__escenas" role="img" :aria-label="descripcion">
      <svg v-for="(e, k) in escenas" :key="k" class="fe__svg" :viewBox="`0 0 ${ANCHO} ${ALTO}`" focusable="false" aria-hidden="true">
        <path class="fe__suelo" :d="`M8 ${SUELO}H${ANCHO - 8}`" />
        <path v-for="(d, j) in adornos.silla" :key="`s${j}`" class="fe__prop" :d="d" />
        <rect v-if="adornos.escalon" class="fe__escalon" :x="adornos.escalon.x" :y="adornos.escalon.y" :width="adornos.escalon.ancho" :height="adornos.escalon.alto" rx="3" />
        <path v-if="adornos.ocho" class="fe__flecha" :d="adornos.ocho" />
        <template v-for="(f, j) in adornos.flechas" :key="`f${j}`">
          <path class="fe__flecha" :d="f.linea" /><path class="fe__flecha" :d="f.punta" />
        </template>
        <path v-for="(d, j) in e.tr.lejos" :key="`l${j}`" class="fe__hueso fe__lejos" :d="d" />
        <path v-for="(d, j) in e.tr.cerca" :key="`c${j}`" class="fe__hueso" :d="d" />
        <circle class="fe__cabeza" :cx="e.tr.cabeza.cx" :cy="e.tr.cabeza.cy" :r="e.tr.cabeza.r" />
        <path class="fe__nariz" :d="e.tr.nariz" />
        <circle v-for="(p, j) in e.tr.puntos" :key="`p${j}`" class="fe__art" :class="{ 'fe__lejos': p.lejos }" :cx="p.x" :cy="p.y" r="4.5" />
        <text v-if="pares && !compacta" class="fe__numero" x="14" y="26">{{ e.n }}</text>
      </svg>
    </div>
    <figcaption v-if="!compacta" class="fe__pie" aria-hidden="true">
      <span v-if="!pares" class="fe__rotulos">
        <span v-for="(t, n) in figura.rotulos || []" :key="n" class="fe__rotulo" :class="{ 'fe__rotulo--oculto': n !== rotuloActual }">{{ t }}</span>
      </span>
      <span v-else class="fe__rotulo">{{ (figura.rotulos || []).slice(0, 2).map((t, n) => `${n + 1}. ${t}`).join("  ·  ") }}</span>
      <span class="fe__vista">{{ vista }}</span>
    </figcaption>
  </figure>
</template>
