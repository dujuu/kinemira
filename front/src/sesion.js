/*
 * Arranque de la pantalla de sesión de la persona mayor (isla Vue): une el plan que entrega el servidor con el
 * transporte de la cámara, el ejecutor y la vista. No tiene lógica propia (es el mismo cableado de
 * app/static/js/paciente/sesion.js, con el componente Vue en lugar de VistaPaciente).
 *
 * El núcleo (máquina, ejecutor, transporte, guía, voz, esqueleto) sigue siendo JavaScript sin compilar y se carga antes
 * como scripts normales: este archivo lo toma de `window.Kinemira`.
 */
import { createApp } from "vue";
import SesionPaciente from "./SesionPaciente.vue";

const K = window.Kinemira;
const raiz = document.getElementById("sesion");
const plan = JSON.parse(raiz.dataset.plan);

const app = createApp(SesionPaciente, {
  marca: raiz.dataset.marca,
  urlResumen: raiz.dataset.urlResumen,
  urlInicio: raiz.dataset.urlInicio,
  onAccion: (nombre) => acciones[nombre] && acciones[nombre](),
  onVideoTerminado: () => ejecutor.videoTerminado(),
});
const vista = app.mount(raiz);
vista.conectarEsqueleto(new K.Esqueleto(document.getElementById("px-esqueleto"), document.getElementById("px-camara")));

const transporte = new K.Transporte({
  video: document.getElementById("px-camara"),
  canvas: document.getElementById("px-captura"),
  io: window.io,
});

// Guía por voz, corrección y refuerzo (HU-18 a HU-20): la voz la fija el kinesiólogo en la ficha de la persona (HU-22).
const voz = new K.Voz({ activa: raiz.dataset.voz === "1" });
const guia = new K.Guia({ frases: JSON.parse(raiz.dataset.frases), voz, vista });
const vistaConGuia = {
  render: (vm) => vista.render(vm),
  error: (texto) => vista.error(texto),
  alConexion: (lenta) => vista.alConexion(lenta),
  alCuadro: (datos) => { vista.alCuadro(datos); guia.alCuadro(datos); },
  alIniciarSerie: () => guia.reiniciar(),
  alCerrarSerie: (resultado) => guia.alCerrarSerie(resultado),
  alTerminar: (vm) => vista.alTerminar(vm),
  alDetener: (vm) => { guia.alCerrar(); vista.alDetener(vm); },
};
// El navegador solo deja hablar tras un toque de la persona: el primero habilita la voz.
raiz.addEventListener("click", () => voz.desbloquear(), { once: true });

const ejecutor = new K.Ejecutor({
  plan, modo: "autoguiado", transporte, vista: vistaConGuia,
  urlToken: raiz.dataset.urlToken, urlPaso: raiz.dataset.urlPaso,
  csrf: document.querySelector('meta[name="csrf-token"]').content,
});

const acciones = {
  "empezar": () => ejecutor.comenzar(),
  "saltar-video": () => ejecutor.saltarVideo(),
  "termine": () => ejecutor.termine(),
  "mas-tiempo": () => ejecutor.masTiempo(),
  "detener": () => ejecutor.detener(),
};

// El navegador frena los temporizadores de una pestaña en segundo plano: al volver se recalcula con el reloj.
document.addEventListener("visibilitychange", () => { if (!document.hidden) ejecutor.tick(); });
// Si se cierra la página a medias, la cámara y la conexión se cortan (el servidor guarda lo realizado).
window.addEventListener("pagehide", () => transporte.cerrarTodo());

ejecutor.empezar();
