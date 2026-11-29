<!--
  Evaluación en tiempo real del kinesiólogo (cámara + conteo + alertas). Reemplaza al HTML de views/kine/cam.html (la
  configuración, el escenario con sus capas y el video tutorial) y a las escrituras en el DOM de la antigua static/js/camara.js.

  Es solo presentación: todo el estado que se ve viene en el objeto reactivo `ui` (lo escribe evaluacion.js) y lo que
  hace el usuario sale como eventos. Los ids se conservan porque los usan evaluacion.js, camara.css y las pruebas.
  El video se agranda con CSS a propósito (adultos mayores) sin subir la resolución de captura (640x480), para no cargar
  red ni CPU en equipos modestos.
-->
<script setup>
import { computed, ref, watch } from "vue";
import FiguraEjercicio from "./FiguraEjercicio.vue";
import { tieneFigura } from "../lib/tiene_figura.js";
import { movimientoParaPaciente, pacienteElegido, textoDeMovimiento, tieneEjercicio } from "../lib/evaluacion_presencial.js";

const props = defineProps({
  ui: { type: Object, required: true },
  tipoFijo: { type: Boolean, default: false },
  nombreFijo: { type: String, default: "" },
  pacientes: { type: Array, default: () => [] },     // si hay, se ofrece «Paciente (opcional)»: asigna la evaluación en vivo a la ficha de uno
  movimientos: { type: Array, default: null },       // los movimientos con ejercicio en la biblioteca (null = no se sabe): con paciente elegido, solo esos sirven
  videos: { type: Object, default: () => ({}) },
});
const emit = defineEmits(["iniciar", "detener", "detectar-camaras", "cambio-filtro", "cambio-voz", "pantalla-completa"]);

const NOMBRES_EJERCICIO = {
  squat: "Sentadilla",
  pushup: "Flexión de brazos",
  sit_to_stand: "Sentarse y pararse (sit-to-stand)",
  knee_extension: "Extensión de rodilla sentado",
  ankle_pump: "Movimientos del tobillo (sentado)",
  knee_flexion: "Flexión de rodilla de pie (posterior del muslo)",
  heel_raise: "Elevaciones de talón (sobre las puntas)",
  toe_raise: "Levantar las puntillas (apoyado en los talones)",
  knee_bend: "Flexión de rodillas (a medio camino)",
  hip_abduction: "Elevación lateral de la pierna (cadera)",
  head_turn: "Giro de cabeza (a cada lado)",
  neck_retraction: "Barbilla hacia atrás (cuello)",
  back_extension: "Extensión de la espalda (de pie)",
  trunk_rotation: "Giro del tronco (a cada lado)",
  tandem_stand: "Postura de talón a punta (sostenida)",
  one_leg_stand: "Apoyo en una pierna (sostenido)",
  side_walk: "Pasos hacia el lado",
  walk_backward: "Pasos hacia atrás",
  tandem_walk: "Pasos de talón a punta",
  tandem_walk_backward: "Pasos de talón a punta hacia atrás",
  heel_walk: "Pasos sobre los talones",
  toe_walk: "Pasos sobre las puntas",
  figure_eight: "Caminar en ocho (vueltas)",
  stair_step: "Subir y bajar escalones",
  walking_plan: "Caminata (minutos caminando)",
  dibujar_articulaciones: "Solo articulaciones (depuración)",
};
// El motor cuenta cada ejercicio en su unidad (lo informa en `unidad_cuenta`): segundos en las posturas, pasos en las caminatas...
const UNIDAD_CORTA = { repeticiones: "reps", segundos: "seg", pasos: "pasos", vueltas: "vueltas", minutos: "min" };
const UNIDAD_LARGA = { repeticiones: "Repeticiones", segundos: "Segundos", pasos: "Pasos", vueltas: "Vueltas", minutos: "Minutos" };
const PRINCIPALES = ["squat", "pushup", "sit_to_stand", "knee_extension"];
const OTAGO = ["ankle_pump", "knee_flexion", "heel_raise", "toe_raise", "knee_bend", "hip_abduction",
  "head_turn", "neck_retraction", "back_extension", "trunk_rotation", "tandem_stand", "one_leg_stand", "side_walk", "walk_backward", "tandem_walk", "tandem_walk_backward", "heel_walk", "toe_walk", "figure_eight", "stair_step", "walking_plan"];

const tituloEjercicio = computed(() => NOMBRES_EJERCICIO[props.ui.tipo] || "");
// La figura reemplaza al video: con figura se muestra la figura; sin figura pero con video, el video; sin ninguno, el aviso.
// Se monta solo donde se ve (tutorial o evaluación en vivo, nunca las dos a la vez): anima en cada cuadro aunque su contenedor esté `hidden`.
const hayFigura = computed(() => tieneFigura(props.ui.tipo));
const figuraEnVivo = computed(() => hayFigura.value && props.ui.enVivo);
// sit_to_stand y los de Otago no tienen video propio: se avisa en vez de mostrar uno equivocado o roto.
const videoTutorial = computed(() => props.videos[props.ui.tipo] || "");
const reproductor = ref(null);
watch(videoTutorial, (src) => { if (!src && reproductor.value) reproductor.value.pause(); });

// Los selectores no cambian mientras corre la sesión ni mientras arranca: el token (con paciente) se pidió con el movimiento y el paciente de ese momento.
// Con un paciente elegido, solo se puede evaluar un movimiento que tenga ejercicio en la biblioteca (el servidor guarda a nombre de ese ejercicio): los
// demás se marcan y no se pueden elegir, y no queda seleccionado uno que no sirve. Sin paciente (modo libre) todo queda como siempre.
const conPaciente = computed(() => Boolean(pacienteElegido(props.pacientes, props.ui.pacienteId)));
const sinEjercicio = (tipo) => conPaciente.value && !tieneEjercicio(props.movimientos, tipo);
watch(() => [props.ui.pacienteId, props.movimientos], () => {
  if (conPaciente.value) props.ui.tipo = movimientoParaPaciente({ movimientos: props.movimientos, tipo: props.ui.tipo, orden: [...PRINCIPALES, ...OTAGO] });
}, { immediate: true });
const bloqueado = computed(() => props.ui.activa || props.ui.iniciarDeshabilitado);
const anchoGauge = computed(() => `${props.ui.gauge}%`);
</script>

<template>
  <section class="gt-card mb-4" aria-labelledby="titulo-configuracion">
    <h2 class="h5" id="titulo-configuracion">Configuración</h2>
    <div class="row g-3">
      <div class="col-12 col-md-5">
        <label class="gt-field__label" for="selectorEjercicio">Ejercicio</label>
        <template v-if="props.tipoFijo">
          <select id="selectorEjercicio" class="form-select form-select-lg" disabled aria-describedby="ayuda-ejercicio-fijo">
            <option :value="ui.tipo" selected>{{ props.nombreFijo }}</option>
          </select>
          <p class="gt-field__help" id="ayuda-ejercicio-fijo">Es el ejercicio de la rutina; no se puede cambiar desde aquí.</p>
        </template>
        <select v-else id="selectorEjercicio" class="form-select form-select-lg" v-model="ui.tipo" :disabled="bloqueado">
          <option v-for="t in PRINCIPALES" :key="t" :value="t" :disabled="sinEjercicio(t)">{{ textoDeMovimiento(NOMBRES_EJERCICIO[t], sinEjercicio(t)) }}</option>
          <optgroup label="Otago (umbrales sin calibrar)">
            <option v-for="t in OTAGO" :key="t" :value="t" :disabled="sinEjercicio(t)">{{ textoDeMovimiento(NOMBRES_EJERCICIO[t], sinEjercicio(t)) }}</option>
          </optgroup>
          <option value="dibujar_articulaciones" :disabled="sinEjercicio('dibujar_articulaciones')">{{ textoDeMovimiento(NOMBRES_EJERCICIO.dibujar_articulaciones, sinEjercicio("dibujar_articulaciones")) }}</option>
        </select>
      </div>
      <div class="col-12 col-md-7">
        <label class="gt-field__label" for="selectorCamara">Cámara</label>
        <!-- Los nombres reales los entrega el navegador solo tras conceder el permiso al menos una vez. -->
        <div class="d-flex flex-wrap gap-2">
          <select id="selectorCamara" class="form-select form-select-lg cam-selector-camara" v-model="ui.camaraElegida" :disabled="bloqueado">
            <option value="">Cámara predeterminada</option>
            <option v-for="c in ui.camaras" :key="c.id" :value="c.id">{{ c.etiqueta }}</option>
          </select>
          <button id="botonActualizarCamaras" class="btn btn-outline-secondary" type="button" :disabled="bloqueado" @click="emit('detectar-camaras')">
            <i class="fa-solid fa-rotate" aria-hidden="true"></i> Detectar cámaras
          </button>
        </div>
      </div>
    </div>
    <!-- Sin paciente (lo que siempre hubo) la evaluación solo prueba la cámara; con uno, se guarda en su ficha. Se fija al pulsar «Iniciar». -->
    <div v-if="pacientes.length" class="row g-3 mt-0">
      <div class="col-12 col-md-5">
        <label class="gt-field__label" for="selectorPaciente">Paciente (opcional)</label>
        <select id="selectorPaciente" class="form-select form-select-lg" v-model="ui.pacienteId" :disabled="bloqueado">
          <option value="">Ninguno (solo probar la cámara)</option>
          <option v-for="p in pacientes" :key="p.id_paciente" :value="p.id_paciente">{{ p.nombre_completo }}</option>
        </select>
      </div>
    </div>
    <!--
      Aportes de visión computacional, conmutables en vivo para comparar antes/después: filtro OneEuro
      (app/vision_filters.py), dibujo del esqueleto en el navegador (modo overlay: el backend solo devuelve coordenadas)
      y guía por voz.
    -->
    <fieldset class="mt-3">
      <legend class="gt-field__label">Opciones</legend>
      <div class="d-flex flex-wrap gap-4">
        <div class="form-check form-switch fs-5">
          <input class="form-check-input" type="checkbox" role="switch" id="checkboxFiltro" v-model="ui.filtro" @change="emit('cambio-filtro', ui.filtro)">
          <label class="form-check-label" for="checkboxFiltro">Suavizado OneEuro</label>
        </div>
        <div class="form-check form-switch fs-5">
          <input class="form-check-input" type="checkbox" role="switch" id="checkboxOverlay" v-model="ui.overlay" :disabled="bloqueado">
          <label class="form-check-label" for="checkboxOverlay">Dibujar en el navegador</label>
        </div>
        <div class="form-check form-switch fs-5">
          <input class="form-check-input" type="checkbox" role="switch" id="checkboxVoz" v-model="ui.voz" @change="emit('cambio-voz', ui.voz)">
          <label class="form-check-label" for="checkboxVoz">Guía por voz</label>
        </div>
      </div>
    </fieldset>
  </section>

  <section id="RTR" :hidden="!ui.enVivo" aria-labelledby="tituloEjercicio">
    <h2 class="h3 mb-3" id="tituloEjercicio">{{ tituloEjercicio }}</h2>

    <!-- canvasEntrada es solo el buffer del que sale el JPEG que se envía al servidor; el usuario no lo ve. -->
    <canvas id="canvasEntrada" hidden></canvas>

    <!--
      Escenario: tres capas del mismo tamaño. 1) <video> de la cámara local (fps nativos), 2) <canvas> con el esqueleto
      vectorial y 3) <img> con el frame anotado del servidor, solo cuando el modo overlay está apagado (comparación en vivo).
    -->
    <div class="row g-3">
      <div class="col-12" :class="{ 'col-lg-8': figuraEnVivo }">
        <div id="escenarioVideo" class="escenario mx-auto">
          <video id="camaraLocal" autoplay playsinline muted class="escenario-capa" :hidden="!ui.modoOverlay"></video>
          <canvas id="canvasOverlay" class="escenario-capa" aria-hidden="true" :hidden="!ui.modoOverlay"></canvas>
          <img id="imagenProcesada" class="escenario-capa" alt="Imagen de la cámara con el esqueleto dibujado" :hidden="ui.modoOverlay">

          <div class="hud hud-arriba">
            <div class="marcador" id="marcador" role="group" :aria-label="UNIDAD_LARGA[ui.unidadCuenta] || 'Repeticiones'">
              <span class="marcador-num" id="contadorTexto">{{ ui.contador }}</span>
              <span class="marcador-lbl">{{ UNIDAD_CORTA[ui.unidadCuenta] || "reps" }}</span>
            </div>
            <!-- Semáforo de la máquina de estados: gris detenido, rojo sin persona, amarillo validando postura, verde contando. -->
            <div class="estado-pill">
              <span :class="['semaforo', ui.semaforo]" id="semaforoEstado" aria-hidden="true"></span>
              <span id="estadoTexto" role="status" aria-live="polite">{{ ui.estadoTexto }}</span>
            </div>
            <button id="botonPantallaCompleta" class="btn btn-sm btn-light" type="button"
                    title="Pantalla completa (modo paciente)" aria-label="Pantalla completa (modo paciente)" @click="emit('pantalla-completa')">
              <i class="fa-solid fa-expand" aria-hidden="true"></i>
            </button>
          </div>

          <div class="hud hud-abajo">
            <div class="gauge-txt">Ángulo <strong id="anguloTexto">{{ ui.angulo }}</strong>°</div>
            <div class="gauge" aria-hidden="true"><div class="gauge-barra" id="gaugeAngulo" :style="{ width: anchoGauge }"></div></div>
          </div>

          <!-- Destello verde al completar una repetición (refuerzo positivo). -->
          <div class="flash-rep" id="flashRep" aria-hidden="true"></div>
        </div>
      </div>
      <!-- Demostración junto a la cámara: cambia sola con el selector, porque depende de `ui.tipo`. -->
      <div v-if="figuraEnVivo" class="col-12 col-lg-4">
        <section class="gt-card" aria-labelledby="titulo-demostracion-vivo">
          <h3 class="h5" id="titulo-demostracion-vivo">Demostración</h3>
          <FiguraEjercicio :tipo="ui.tipo" :nombre="tituloEjercicio" />
        </section>
      </div>
    </div>

    <!-- El paciente de la sesión autorizó el video: se avisa que se graba (texto, no un botón). Sin paciente (modo libre) nunca aparece. -->
    <p v-if="ui.grabando" class="aviso-grabacion" role="status"><i class="fa-solid fa-video" aria-hidden="true"></i> Se está grabando este ejercicio</p>

    <div class="gt-actions-row justify-content-center my-3">
      <button id="botonIniciar" class="btn btn-success btn-lg px-4" :disabled="ui.iniciarDeshabilitado" @click="emit('iniciar')">
        <i class="fa-solid fa-play" aria-hidden="true"></i> Iniciar
      </button>
      <button id="botonDetener" class="btn btn-danger btn-lg px-4" :disabled="!ui.activa" @click="emit('detener')">
        <i class="fa-solid fa-stop" aria-hidden="true"></i> Detener
      </button>
    </div>

    <!-- Diagnóstico: resolución/fps que negoció la cámara y fps real de punta a punta. -->
    <p class="text-center gt-text-muted small mb-2"><span id="diagnosticoCamaraTexto">{{ ui.diagnostico }}</span></p>

    <!-- Alertas (asimetría, movimiento brusco, repetición incompleta, errores de forma, varias personas). -->
    <div id="alertasContenedor" class="d-flex flex-wrap justify-content-center gap-2 my-2 fs-5" role="status" aria-live="polite">
      <span v-for="(a, i) in ui.alertas" :key="i" :class="['badge', ...a.clase.split(' '), 'fs-6', 'p-2']">{{ a.texto }}</span>
    </div>
  </section>

  <section id="videoTutorial" class="gt-card" :hidden="ui.enVivo" aria-labelledby="titulo-tutorial">
    <h2 class="h3" id="titulo-tutorial">{{ hayFigura ? "Demostración" : "Video tutorial" }}</h2>
    <FiguraEjercicio v-if="hayFigura && !ui.enVivo" :tipo="ui.tipo" :nombre="tituloEjercicio" />
    <template v-else-if="!hayFigura">
      <video id="videoTutorialPlayer" ref="reproductor" controls class="video-tutorial" :src="videoTutorial || undefined" :hidden="!videoTutorial"></video>
      <p id="videoTutorialAviso" class="gt-text-muted" :hidden="Boolean(videoTutorial)">
        Video tutorial pendiente de grabar para este ejercicio.
      </p>
    </template>
  </section>
</template>
