<!--
  Sesión supervisada (HU-17): el kinesiólogo conduce la MISMA cápsula que la persona hace sola, con el mismo ejecutor, pero
  con los controles en su mano y con el detalle técnico que a la persona no se le muestra. Reemplaza a
  app/static/js/capsula/supervision.js y al bloque de HTML de sesionSupervisada.html. Mismas clases (Bootstrap) y data-*.
-->
<script setup>
import { computed, shallowRef, ref } from "vue";
import FiguraEjercicio from "./FiguraEjercicio.vue";
import { tieneFigura } from "../lib/tiene_figura.js";
import { crearGuardia } from "../lib/clic_repetido.js";

const props = defineProps({
  plan: { type: Object, required: true },
  vozInicial: { type: Boolean, default: false },
  nombrePila: { type: String, default: "" },
});
const emit = defineEmits(["accion", "voz", "video-terminado"]);

const FASES = {
  inicial: "Sin empezar", video: "Mostrando el video", presentando: "Listo para empezar el ejercicio", ejecutando: "En curso",
  descansando: "Descansando", terminada: "Cápsula terminada", detenida: "Sesión detenida",
};
const ESTADOS = {
  sin_persona: "Sin persona en cuadro", validando_postura: "Validando la postura inicial", contando: "Contando",
  persona_perdida: "Se perdió el seguimiento",
};

const vm = shallowRef({ fase: "inicial" });
const mensajeError = ref("");
const angulo = ref("—");
const deteccion = ref("—");
const alertas = ref("—");
const correccion = ref("—");
const refuerzo = ref("—");
const vozActiva = ref(props.vozInicial);

const paso = computed(() => vm.value.paso || null);
const fase = computed(() => vm.value.fase);
const tipo = computed(() => (vm.value.sinCamara ? "declarado" : (paso.value ? paso.value.tipo : "")));
const ejercicio = computed(() => (paso.value ? `Ejercicio ${vm.value.numero} de ${vm.value.total}: ${paso.value.nombre}` : ""));
const dosis = computed(() => {
  const p = paso.value;
  return p ? `${p.dosis_texto}${p.apoyo_texto ? " · " + p.apoyo_texto : ""}${p.tobillera_kg ? " · pesa " + p.tobillera_kg + " kg" : ""}` : "";
});
const serie = computed(() => (paso.value && paso.value.series > 1 ? `Serie ${vm.value.serie} de ${paso.value.series}` : ""));
const medida = computed(() => {
  const v = vm.value;
  if (v.fase === "ejecutando") {
    if (tipo.value === "camara") return `${v.conteo} de ${v.objetivo} ${(paso.value && paso.value.unidad) || "repeticiones"}`;
    if (tipo.value === "tiempo") return `${v.segundosTiempo ?? 0} s restantes`;
    return "Esperando que la persona termine";
  }
  return v.fase === "descansando" ? `Descanso: ${v.segundosDescanso ?? 0} s` : "";
});
// Al final se dice que no quedo guardado (el ejecutor ya reintento un par de veces por su cuenta).
const alFinal = computed(() => fase.value === "terminada" || fase.value === "detenida");
const sinGuardar = computed(() => {
  const n = vm.value.sinGuardar || 0;
  return alFinal.value && !vm.value.guardando && n ? `${n === 1 ? "Una serie no quedó guardada" : `${n} series no quedaron guardadas`}. ${
    vm.value.porReintentar ? "Revisa la conexión a internet e inténtalo otra vez antes de salir." : "Anótalo en las observaciones del paciente."}` : "";
});
const habilitado = computed(() => ({
  comenzar: fase.value === "presentando",
  "saltar-video": fase.value === "video",
  termine: fase.value === "ejecutando" && tipo.value === "declarado",
  "mas-tiempo": fase.value === "descansando" && Boolean(vm.value.puedeExtender),
  "saltar-paso": ["video", "presentando", "ejecutando", "descansando"].includes(fase.value),
  detener: !["terminada", "detenida", "inicial"].includes(fase.value),
}));

const permite = crearGuardia();
function pulsar(evento, nombre) { if (permite(evento, nombre)) emit("accion", nombre); }

function cambiarVoz(ev) {
  vozActiva.value = ev.target.checked;
  emit("voz", vozActiva.value);
}

// ---- Interfaz que usan el ejecutor y la guía ------------------------------------------------------------------
function render(nuevo) { vm.value = { ...nuevo }; }

// Detalle técnico de cada cuadro: lo que la persona mayor no ve.
function alCuadro(d) {
  const a = d.angulo_cadera ?? d.angulo_codo ?? d.angulo_rodilla ?? d.angulo_principal;
  angulo.value = typeof a === "number" ? `${a.toFixed(0)}°` : "—";
  deteccion.value = ESTADOS[d.estado_sesion] || (d.detectado ? "Detectado" : "Sin persona");
  const lista = [];
  if (d.alerta_asimetria) lista.push("Asimetría entre lados");
  if (d.movimiento_brusco) lista.push("Movimiento brusco");
  if (d.repeticion_incompleta) lista.push("Repetición incompleta");
  (d.errores_forma || []).filter((e) => e.alerta).forEach((e) => lista.push(e.mensaje));
  alertas.value = lista.length ? lista.join(" · ") : "Sin alertas";
}

// Lo que ve la persona mayor (y dice la voz), para que el profesional sepa que se le está mostrando.
function mostrarCorreccion(texto) { correccion.value = texto || "—"; }
function mostrarRefuerzo(texto) { refuerzo.value = texto; }
function alConexion(lenta) { deteccion.value = lenta ? "Conexión lenta: la imagen llega con retraso" : "Conexión normal"; }
function mostrarError(texto) { mensajeError.value = texto; }
function alTerminar(modelo) { render({ ...modelo, fase: "terminada" }); }
function alDetener(modelo) { render({ ...modelo, fase: "detenida" }); }

defineExpose({ render, alCuadro, mostrarCorreccion, mostrarRefuerzo, alConexion, alTerminar, alDetener, error: mostrarError });
</script>

<template>
  <p class="gt-text-muted">Tú conduces la cápsula: el recorrido, los tiempos y el guardado son los mismos que cuando la persona la hace sola, y el resultado
    queda marcado como «supervisado». Los datos técnicos son solo para ti.</p>
  <p class="alert alert-danger" role="alert" data-campo="error" :hidden="!mensajeError">{{ mensajeError }}</p>

  <div class="alert alert-warning" role="alert" data-campo="sin-guardar" :hidden="!sinGuardar">
    {{ sinGuardar }}
    <button v-if="vm.porReintentar" type="button" class="btn btn-outline-secondary ms-2" data-accion="guardar-otra-vez" @click="pulsar($event, 'guardar-otra-vez')">Intentar otra vez</button>
  </div>

  <div class="row g-4">
    <section class="col-12 col-lg-7 gt-card" aria-labelledby="titulo-sesion">
      <h2 class="h5" id="titulo-sesion">Ahora</h2>
      <p class="fs-4 mb-1" data-campo="ejercicio">{{ ejercicio }}</p>
      <p class="mb-1" data-campo="dosis">{{ dosis }}</p>
      <p class="mb-1 gt-text-muted" data-campo="serie">{{ serie }}</p>
      <p class="mb-3"><strong data-campo="fase">{{ FASES[fase] || fase }}</strong><template v-if="vm.guardando"> · guardando…</template> · <span data-campo="medida">{{ medida }}</span></p>
      <div data-bloque="camara" :hidden="!(fase === 'ejecutando' && tipo === 'camara')">
        <div class="gt-escenario">
          <video id="camaraLocal" autoplay muted playsinline aria-label="Imagen de la cámara"></video>
          <canvas id="canvasEntrada" hidden></canvas>
        </div>
      </div>
      <video data-campo="video" muted autoplay playsinline hidden aria-hidden="true" @ended="emit('video-terminado')"></video>
      <div class="gt-actions-row mt-3">
        <button type="button" class="btn btn-success" data-accion="comenzar" :disabled="!habilitado.comenzar" @click="pulsar($event, 'comenzar')">Comenzar el ejercicio</button>
        <button type="button" class="btn btn-outline-secondary" data-accion="saltar-video" :disabled="!habilitado['saltar-video']" @click="pulsar($event, 'saltar-video')">Saltar el video</button>
        <button type="button" class="btn btn-outline-secondary" data-accion="termine" :disabled="!habilitado.termine" @click="pulsar($event, 'termine')">Terminó</button>
        <button type="button" class="btn btn-outline-secondary" data-accion="mas-tiempo" :disabled="!habilitado['mas-tiempo']" @click="pulsar($event, 'mas-tiempo')">Más tiempo de descanso</button>
        <button type="button" class="btn btn-outline-secondary" data-accion="saltar-paso" :disabled="!habilitado['saltar-paso']" @click="pulsar($event, 'saltar-paso')">Saltar este ejercicio</button>
        <button type="button" class="btn btn-outline-danger" data-accion="detener" :disabled="!habilitado.detener" @click="pulsar($event, 'detener')">Detener la sesión</button>
      </div>
      <button type="button" class="btn btn-primary mt-3" data-accion="empezar" @click="pulsar($event, 'empezar')">Empezar la cápsula</button>
    </section>

    <!-- Columna derecha: la demostración (la misma figura que ve la persona) arriba, y el detalle técnico debajo. -->
    <div class="col-12 col-lg-5">
      <section v-if="paso && tieneFigura(paso.tipo_evaluacion)" class="gt-card mb-4" aria-labelledby="titulo-demostracion">
        <h2 class="h5" id="titulo-demostracion">Demostración</h2>
        <FiguraEjercicio :tipo="paso.tipo_evaluacion" :nombre="paso.nombre" />
      </section>

      <section class="gt-card" aria-labelledby="titulo-tecnico">
        <h2 class="h5" id="titulo-tecnico">Detalle técnico</h2>
        <dl class="gt-dl">
          <dt>Detección</dt><dd data-campo="estado-deteccion">{{ deteccion }}</dd>
          <dt>Ángulo principal</dt><dd data-campo="angulo">{{ angulo }}</dd>
          <dt>Alertas</dt><dd data-campo="alertas">{{ alertas }}</dd>
          <dt>Corrección que ve la persona</dt><dd data-campo="correccion">{{ correccion }}</dd>
          <dt>Último refuerzo</dt><dd data-campo="refuerzo">{{ refuerzo }}</dd>
        </dl>
        <div class="form-check form-switch mb-3">
          <input class="form-check-input" type="checkbox" role="switch" id="interruptor-voz" data-accion="voz" :checked="vozActiva" @change="cambiarVoz">
          <label class="form-check-label" for="interruptor-voz">Guía por voz</label>
          <div class="form-text">Cambia en vivo y queda guardado para {{ props.nombrePila }}.</div>
        </div>
        <h3 class="h6">Secuencia</h3>
        <ol class="mb-0"><li v-for="(p, i) in props.plan.pasos" :key="i">{{ p.nombre }} <span class="gt-text-muted">· {{ p.dosis_texto }}</span></li></ol>
      </section>
    </div>
  </div>
</template>
