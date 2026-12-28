<!--
  Pantalla de sesión de la persona mayor (HU-15/HU-16), como componente Vue.

  Reemplaza a app/static/js/paciente/vista.js + el bloque de <section> de views/paciente/sesion.html. No decide nada:
  el ejecutor (capsula/ejecutor.js, sin cambios) le entrega el modelo de vista (`vm`) y este componente lo dibuja.
  Conserva las mismas clases CSS, atributos data-* y roles ARIA, de modo que paciente-app.css, axe y las pruebas del
  navegador siguen valiendo. Regla de HU-16: como máximo DOS acciones visibles por pantalla, «Detener» incluida.
-->
<script setup>
import { computed, nextTick, ref, shallowRef } from "vue";
import FiguraEjercicio from "./FiguraEjercicio.vue";
import { tieneFigura } from "../lib/tiene_figura.js";
import { accionSecundaria as papelDelBoton } from "../lib/accion_ejecucion.js";

const props = defineProps({
  marca: { type: String, required: true },
  urlResumen: { type: String, required: true },
  urlInicio: { type: String, required: true },
});
const emit = defineEmits(["accion", "video-terminado"]);

const ESTADO_CAMARA = {
  sin_persona: "No te veo. Colócate frente a la cámara.",
  validando_postura: "Ponte en la posición de inicio y espera sin moverte.",
  persona_perdida: "Te perdí un momento. Vuelve frente a la cámara.",
  contando: "Sigue así.",
};
const AVISO = {
  otro_lado: "Ahora hazlo del otro lado.",
  sin_camara: "No usaremos la cámara en este ejercicio.",
};
const TIEMPO_REFUERZO_MS = 8000;
const TEXTO_INTERRUPCION = {
  capsula: { titulo: "Tu cápsula cambió", texto: "Tu kinesiólogo cambió tus ejercicios. Vuelve al inicio para ver los de hoy." },
  sesion: { titulo: "Tu sesión se cerró", texto: "Abre otra vez el enlace que te dieron para seguir." },
};
const TEXTO_CORTE = {
  cortada: "Se cortó tu conexión a internet. Espera un momento: cuando vuelva, el ejercicio sigue. Si no vuelve, toca «Detener».",
  vuelta: "Volvió tu conexión. Esta serie se cuenta otra vez desde el principio.",
};
// El botón junto a «Detener» en la ejecución es uno solo (HU-16: dos acciones como máximo) y cambia de papel según el momento.
const SECUNDARIA = {
  "termine": { texto: "Terminé", icono: "fa-check" },
  "pausa": { texto: "Pausa", icono: "fa-pause" },
  "ver-ejemplo": { texto: "Ver ejemplo", icono: "fa-eye" },
  "reanudar": { texto: "Seguir con el ejercicio", icono: "fa-play" },
};

const vm = shallowRef({ fase: "inicial" });
const mensajeError = ref("");
const correccion = ref("");
const refuerzo = ref("");
const conexionLenta = ref(false);
const interrupcion = ref("");         // por qué se cortó el recorrido sin que la persona lo pidiera: "capsula" (la cambiaron o la quitaron) o "sesion" (se perdió)
const corte = ref("");                // "cortada": se fue internet y se espera que vuelva; "vuelta": volvió (aviso breve); "": todo normal
const grabando = ref(false);          // el ejercicio se está grabando en video (el transporte avisa; el aviso es texto, no un botón)
const estadoCamara = ref("");
const estadoEscenario = ref("espera");

let esqueleto = null;
let tipoMedido = null;
let faseVisible = null;
let temporizadorRefuerzo = null;
let temporizadorCorte = null;
// Al pausar o seguir, la pantalla cambia de forma y los botones se mueven: con un doble toque (o un temblor) el segundo toque
// podría caer sobre «Detener», que quedó justo debajo, y cortar la sesión sin querer. Por eso, durante un instante después de
// cada cambio de pausa, los dos botones del ejercicio no hacen nada. La guarda va aquí y no en el ejecutor, que también
// recibe las acciones del kinesiólogo.
const ESPERA_TRAS_PAUSA_MS = 700;
let quietoHasta = 0;

const terminal = computed(() => vm.value.fase === "terminada" || vm.value.fase === "detenida");
const pantalla = computed(() => (vm.value.fase === "inicial" ? "presentando" : vm.value.fase));
const paso = computed(() => vm.value.paso || null);
const encabezado = computed(() => (paso.value && !terminal.value ? `Ejercicio ${vm.value.numero} de ${vm.value.total}` : ""));
const hayPuntos = computed(() => Boolean(vm.value.total) && !terminal.value);
const tipo = computed(() => (paso.value ? (vm.value.sinCamara ? "declarado" : paso.value.tipo) : null));
// La pausa se lee siempre del modelo (la máquina la quita sin avisar al detener, saltar o perder la cámara): nada se guarda aparte.
const pausado = computed(() => vm.value.pausado === true);
const hayFigura = computed(() => Boolean(paso.value) && tieneFigura(paso.value.tipo_evaluacion));
const accionSecundaria = computed(() => papelDelBoton({ tipo: tipo.value, pausado: pausado.value, hayFigura: hayFigura.value }));
const secundaria = computed(() => SECUNDARIA[accionSecundaria.value] || null);
const detalles = computed(() => {
  const p = paso.value;
  if (!p) return "";
  return [p.apoyo_texto, p.tobillera_kg ? `Pesa de tobillo: ${p.tobillera_kg} kg` : null].filter(Boolean).join(" · ");
});
const aviso = computed(() => AVISO[vm.value.aviso] || "");
const serie = computed(() => (paso.value && paso.value.series > 1 ? `Serie ${vm.value.serie} de ${paso.value.series}` : ""));
const conteo = computed(() => (tipo.value === "camara" ? `${vm.value.conteo} de ${vm.value.objetivo}` : ""));
const hechos = computed(() => {
  const n = vm.value.ejerciciosCompletos;
  return typeof n === "number" ? `Hiciste ${n} ${n === 1 ? "ejercicio" : "ejercicios"}.` : "";
});
// En la pantalla final solo se cuenta lo que el servidor confirmó; si algo no se pudo guardar, se dice y se puede intentar otra vez.
const guardando = computed(() => Boolean(vm.value.guardando));
const sinGuardar = computed(() => {
  const n = vm.value.sinGuardar || 0;
  if (!n || guardando.value) return "";
  const cuantas = n === 1 ? "Una serie no se pudo guardar." : `${n} series no se pudieron guardar.`;
  return vm.value.porReintentar ? `${cuantas} Revisa tu internet y toca «Intentar otra vez».` : `${cuantas} Cuéntaselo a tu kinesiólogo.`;
});
const tituloDetenida = computed(() => {
  if (interrupcion.value) return TEXTO_INTERRUPCION[interrupcion.value].titulo;
  if (guardando.value) return "Guardando lo que hiciste…";
  return sinGuardar.value ? "Faltó guardar una parte" : "Guardamos lo que hiciste";
});
const siguiente = computed(() => (vm.value.siguiente ? vm.value.siguiente.nombre : "el mismo ejercicio otra vez"));

function claseDelPunto(i) {
  return "px-punto" + (i < vm.value.numero ? " px-punto--hecho" : i === vm.value.numero ? " px-punto--actual" : "");
}

// ---- Interfaz que usan el ejecutor y la guía (la misma que tenía VistaPaciente) ----------------------------------
function render(nuevo) {
  const estabaPausado = pausado.value;
  const faseAnterior = vm.value.fase;
  vm.value = { ...nuevo };
  // Un aviso de error (sin cámara, no se pudo guardar...) habla de lo que acaba de pasar: al pasar a otro ejercicio o descanso ya no
  // corresponde y confunde. En las pantallas finales se deja: ahí está lo último que la persona debe saber.
  if (faseAnterior !== vm.value.fase && !terminal.value) { mensajeError.value = ""; if (corte.value === "vuelta") corte.value = ""; }
  if (terminal.value || pausado.value) ocultarAvisosDeGuia();
  tipoMedido = tipo.value === "camara" ? (paso.value && paso.value.tipo_evaluacion) : null;
  if (tipo.value !== "camara" && esqueleto) esqueleto.limpiar();
  enfocar(pantalla.value);
  if (pausado.value !== estabaPausado) {
    quietoHasta = performance.now() + ESPERA_TRAS_PAUSA_MS;
    // Lo último que mostró la cámara antes de pausar no debe reaparecer al seguir (el trazo y el «Sigue así.» ya no valen).
    if (pausado.value) {
      estadoCamara.value = "";
      estadoEscenario.value = "espera";
      if (esqueleto) esqueleto.limpiar();
    }
    // La pantalla cambia de alto: se vuelve arriba para que el título y la figura queden a la vista.
    if (typeof window !== "undefined") window.scrollTo(0, 0);
    // Al pausar o seguir, el foco vuelve al título (que cambia de texto): quien usa lector de pantalla oye en qué quedó el ejercicio.
    if (pantalla.value === "ejecutando") enfocarTitulo("ejecutando");
  }
}

// Un doble toque (o doble clic) es casi siempre un descuido de quien tiembla o no suelta rápido el dedo: el primer toque cambia
// la pantalla y el segundo caería sobre OTRO botón que quedó en el mismo lugar (p. ej. «Empezar» y justo debajo «Ver ejemplo», que
// pausa el ejercicio). El navegador numera los clics seguidos en `detail`: del segundo en adelante no se toman en cuenta.
function esRepeticion(evento) {
  return Boolean(evento && evento.detail > 1);
}

function tocar(evento, nombre) {
  if (esRepeticion(evento)) return;
  emit("accion", nombre);
}

function accionEjecucion(evento, nombre) {
  if (esRepeticion(evento) || performance.now() < quietoHasta) return;
  emit("accion", nombre);
}

// Al cambiar de pantalla el foco va a su título: quien usa lector de pantalla oye de qué trata la nueva.
function enfocar(nombre) {
  if (faseVisible === nombre) return;
  faseVisible = nombre;
  enfocarTitulo(nombre);
}

function enfocarTitulo(nombre) {
  nextTick(() => {
    const titulo = document.querySelector(`#sesion [data-pantalla="${nombre}"] [data-titulo]`);
    if (titulo) titulo.focus({ preventScroll: true });
  });
}

function alCuadro(datos) {
  estadoCamara.value = ESTADO_CAMARA[datos.estado_sesion] || (datos.detectado === false ? ESTADO_CAMARA.sin_persona : "");
  // El borde cambia de color con el estado, igual que el trazo: verde = bien, ámbar = ajustar, azul = esperando.
  estadoEscenario.value = datos.alerta_forma ? "ajustar" : (datos.estado_sesion === "contando" ? "bien" : "espera");
  if (esqueleto) esqueleto.dibujar(datos, tipoMedido);
}

function mostrarCorreccion(texto) { correccion.value = texto || ""; }

function ocultarAvisosDeGuia() {
  correccion.value = "";
  clearTimeout(temporizadorRefuerzo);
  refuerzo.value = "";
}

function mostrarRefuerzo(texto) {
  refuerzo.value = texto;
  clearTimeout(temporizadorRefuerzo);
  temporizadorRefuerzo = setTimeout(() => { refuerzo.value = ""; }, TIEMPO_REFUERZO_MS);
}

function alConexion(lenta) { conexionLenta.value = Boolean(lenta); }
// Se cortó o volvió la conexión con el servidor. Mientras está cortada lo último que mostró la cámara ya no vale: se borra para que
// la persona no crea que sigue contando.
function alCorte(estado) {
  clearTimeout(temporizadorCorte);
  corte.value = estado || "";
  if (corte.value === "cortada") {
    estadoCamara.value = "";
    estadoEscenario.value = "espera";
    if (esqueleto) esqueleto.limpiar();
  } else if (corte.value === "vuelta") {
    temporizadorCorte = setTimeout(() => { corte.value = ""; }, TIEMPO_REFUERZO_MS);
  }
}
function alGrabar(activo) { grabando.value = Boolean(activo); }
function mostrarError(texto) { mensajeError.value = texto; }
// «No pudimos guardar este ejercicio, pero puedes seguir» ya no corresponde al final: ahí se dice cuántas series faltaron.
function alTerminar(modelo) { if (modelo.sinGuardar) mensajeError.value = ""; render({ ...modelo, fase: "terminada" }); }
function alDetener(modelo) { if (modelo.sinGuardar) mensajeError.value = ""; render({ ...modelo, fase: "detenida" }); }
function alInterrumpir(codigo, modelo) { interrupcion.value = codigo; render({ ...modelo, fase: "detenida" }); }
function conectarEsqueleto(e) { esqueleto = e; }

defineExpose({
  render, alCuadro, mostrarCorreccion, mostrarRefuerzo, alConexion, alCorte, alGrabar, alTerminar, alDetener, alInterrumpir, conectarEsqueleto,
  error: mostrarError,
});
</script>

<template>
  <header class="px-cabecera" :class="{ 'px-cabecera--en-pausa': pausado }">
    <span class="px-marca"><span class="px-marca__sello" aria-hidden="true"></span>{{ props.marca }}</span>
    <p class="px-etiqueta-paso" data-campo="encabezado" aria-live="polite">{{ encabezado }}</p>
    <div class="px-puntos" data-campo="puntos" aria-hidden="true" :hidden="!hayPuntos">
      <span v-for="i in (hayPuntos ? vm.total : 0)" :key="i" :class="claseDelPunto(i)"></span>
    </div>
  </header>
  <p class="px-mensaje px-mensaje--error" data-campo="error" role="alert" :hidden="!mensajeError">{{ mensajeError }}</p>
  <p class="px-mensaje px-mensaje--aviso px-centro" data-campo="corte" role="status" :hidden="!corte">{{ TEXTO_CORTE[corte] }}</p>
  <!-- Lo que la guía dice también se ve: una corrección a la vez y el refuerzo (la voz es una ayuda, no la única vía). -->
  <p class="px-mensaje px-mensaje--aviso px-centro" data-campo="correccion" role="status" :hidden="!correccion">{{ correccion }}</p>
  <p class="px-mensaje px-mensaje--exito px-centro" data-campo="refuerzo" role="status" :hidden="!refuerzo">{{ refuerzo }}</p>

  <section data-pantalla="video" :hidden="pantalla !== 'video'">
    <h1 class="px-titulo" tabindex="-1" data-titulo>Mira cómo se hace</h1>
    <video class="px-video" data-campo="video" muted autoplay playsinline :src="paso && paso.video ? paso.video : undefined"
           aria-label="Video que muestra cómo se hace el ejercicio" @ended="emit('video-terminado')" @error="emit('video-terminado')"></video>
    <div class="px-acciones">
      <button type="button" class="px-boton px-boton--secundario" data-accion="saltar-video" @click="tocar($event, 'saltar-video')"><i class="fa-solid fa-forward-step" aria-hidden="true"></i>Saltar el video</button>
      <button type="button" class="px-boton px-boton--peligro" data-accion="detener" @click="tocar($event, 'detener')">Detener</button>
    </div>
  </section>

  <section data-pantalla="presentando" :hidden="pantalla !== 'presentando'">
    <h1 class="px-titulo" tabindex="-1" data-titulo data-campo="nombre">{{ paso ? paso.nombre : "" }}</h1>
    <p class="px-chip"><i class="fa-solid fa-rotate-right" aria-hidden="true"></i><span data-campo="dosis">{{ paso ? paso.dosis_texto : "" }}</span></p>
    <FiguraEjercicio v-if="pantalla === 'presentando' && paso && paso.tipo_evaluacion" :tipo="paso.tipo_evaluacion" :nombre="paso.nombre" />
    <p class="px-texto px-suave" data-campo="detalles" :hidden="!detalles">{{ detalles }}</p>
    <p class="px-mensaje px-mensaje--aviso" data-campo="aviso" :hidden="!aviso">{{ aviso }}</p>
    <ol class="px-instrucciones" data-campo="instrucciones">
      <li v-for="(texto, i) in (paso && paso.instrucciones) || []" :key="i">{{ texto }}</li>
    </ol>
    <div class="px-acciones">
      <button type="button" class="px-boton" data-accion="empezar" @click="tocar($event, 'empezar')"><i class="fa-solid fa-play" aria-hidden="true"></i>Empezar</button>
      <button type="button" class="px-boton px-boton--peligro" data-accion="detener" @click="tocar($event, 'detener')">Detener</button>
    </div>
  </section>

  <section data-pantalla="ejecutando" :class="{ 'px-en-pausa': pausado }" :hidden="pantalla !== 'ejecutando'">
    <h1 :class="pausado ? 'px-grande px-centro' : 'px-visualmente-oculto'" tabindex="-1" data-titulo>{{ pausado ? "Ejercicio en pausa" : "Haz el ejercicio" }}</h1>
    <p class="px-chip px-chip--centro" data-campo="serie">{{ serie }}</p>
    <div data-bloque="camara" :hidden="tipo !== 'camara' || pausado">
      <div class="px-escenario" data-campo="escenario" :data-estado="estadoEscenario">
        <video id="px-camara" autoplay muted playsinline aria-label="Tu imagen en la cámara"></video>
        <canvas id="px-esqueleto" class="px-escenario__capa" aria-hidden="true"></canvas>
      </div>
      <canvas id="px-captura" hidden></canvas>
      <div class="px-marcador">
        <p class="px-numero px-centro" data-campo="conteo" aria-live="off">{{ conteo }}</p>
        <p class="px-grande px-centro" data-campo="estado-camara" aria-live="polite">{{ estadoCamara }}</p>
      </div>
      <p class="px-mensaje px-mensaje--aviso px-centro" data-campo="conexion" role="status" :hidden="!conexionLenta">Tu conexión está lenta. Puede que el conteo se retrase un poco; sigue con calma.</p>
      <!-- Aviso, no acción: solo texto. Está dentro del bloque de la cámara, así que al pausar (Ver ejemplo) se oculta junto con ella. -->
      <p class="px-mensaje px-mensaje--aviso px-centro" data-campo="grabando" role="status" :hidden="!grabando"><i class="fa-solid fa-video" aria-hidden="true"></i> Se está grabando este ejercicio</p>
    </div>
    <div data-bloque="tiempo" :hidden="tipo !== 'tiempo' || pausado">
      <div class="px-anillo">
        <p class="px-numero px-centro" data-campo="segundos-tiempo" aria-live="off">{{ vm.segundosTiempo ?? 0 }}</p>
        <p class="px-grande px-centro">segundos</p>
      </div>
    </div>
    <div data-bloque="declarado" :hidden="tipo !== 'declarado'">
      <FiguraEjercicio v-if="pantalla === 'ejecutando' && tipo === 'declarado' && hayFigura" :tipo="paso.tipo_evaluacion" :nombre="paso.nombre" />
      <div class="px-marcador">
        <p class="px-titulo px-centro" data-campo="dosis-ejecucion">{{ paso ? paso.dosis_texto : "" }}</p>
        <p class="px-grande px-centro" data-campo="aviso-ejecucion">{{ aviso }}</p>
      </div>
    </div>
    <!-- En pausa se ve la figura grande (la cámara queda conectada pero oculta: ya no hay nada que tapar). -->
    <div class="px-ejemplo" data-bloque="ejemplo" :hidden="!pausado">
      <FiguraEjercicio v-if="pausado && hayFigura" :tipo="paso.tipo_evaluacion" :nombre="paso.nombre" />
    </div>
    <div class="px-acciones">
      <button type="button" class="px-boton" :class="{ 'px-boton--secundario': accionSecundaria === 'ver-ejemplo' || accionSecundaria === 'pausa' }" :data-accion="accionSecundaria" :hidden="!accionSecundaria" @click="accionEjecucion($event, accionSecundaria)"><i v-if="secundaria" class="fa-solid" :class="secundaria.icono" aria-hidden="true"></i>{{ secundaria ? secundaria.texto : "" }}</button>
      <button type="button" class="px-boton px-boton--peligro" data-accion="detener" @click="accionEjecucion($event, 'detener')">Detener</button>
    </div>
  </section>

  <section data-pantalla="descansando" :hidden="pantalla !== 'descansando'">
    <h1 class="px-titulo px-centro" tabindex="-1" data-titulo>Descansa</h1>
    <div class="px-anillo">
      <p class="px-numero px-centro" data-campo="segundos-descanso" aria-live="off">{{ vm.segundosDescanso ?? 0 }}</p>
      <p class="px-grande px-centro">segundos</p>
    </div>
    <p class="px-grande px-centro">Sigue: <strong data-campo="nombre-descanso">{{ siguiente }}</strong></p>
    <div class="px-acciones">
      <button type="button" class="px-boton px-boton--secundario" data-accion="mas-tiempo" :hidden="!vm.puedeExtender" @click="tocar($event, 'mas-tiempo')"><i class="fa-solid fa-plus" aria-hidden="true"></i>Más tiempo</button>
      <button type="button" class="px-boton px-boton--peligro" data-accion="detener" @click="tocar($event, 'detener')">Detener</button>
    </div>
  </section>

  <section data-pantalla="terminada" class="px-bienvenida" :hidden="pantalla !== 'terminada'">
    <span class="px-insignia px-insignia--exito" aria-hidden="true"><i class="fa-solid fa-circle-check"></i></span>
    <h1 class="px-titulo px-centro" tabindex="-1" data-titulo>¡Muy bien, terminaste!</h1>
    <p class="px-grande px-centro" data-campo="hechos" role="status">{{ guardando ? "Guardando lo que hiciste…" : hechos }}</p>
    <p class="px-mensaje px-mensaje--aviso px-centro" data-campo="sin-guardar" role="alert" :hidden="!sinGuardar">{{ sinGuardar }}</p>
    <div class="px-acciones" :hidden="guardando">
      <button v-if="vm.porReintentar" type="button" class="px-boton" data-accion="guardar-otra-vez" @click="tocar($event, 'guardar-otra-vez')">Intentar otra vez</button>
      <a class="px-boton" :class="{ 'px-boton--secundario': vm.porReintentar }" :href="props.urlResumen">Ver cómo me fue</a>
    </div>
  </section>

  <section data-pantalla="detenida" class="px-bienvenida" :hidden="pantalla !== 'detenida'">
    <span class="px-insignia px-insignia--aviso" aria-hidden="true"><i class="fa-solid fa-mug-hot"></i></span>
    <h1 class="px-titulo px-centro" tabindex="-1" data-titulo>{{ tituloDetenida }}</h1>
    <p class="px-grande px-centro">{{ interrupcion ? TEXTO_INTERRUPCION[interrupcion].texto : "Cuando quieras, puedes seguir." }}</p>
    <p class="px-mensaje px-mensaje--aviso px-centro" role="alert" :hidden="!sinGuardar">{{ sinGuardar }}</p>
    <div class="px-acciones" :hidden="guardando">
      <button v-if="vm.porReintentar && !interrupcion" type="button" class="px-boton" data-accion="guardar-otra-vez" @click="tocar($event, 'guardar-otra-vez')">Intentar otra vez</button>
      <a class="px-boton" :class="{ 'px-boton--secundario': vm.porReintentar && !interrupcion }" :href="props.urlInicio">Volver al inicio</a>
    </div>
  </section>
</template>
