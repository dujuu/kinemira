/*
 * Arranque de la pantalla de sesion de la persona mayor: une el plan que entrega el servidor con el transporte de la
 * camara, el ejecutor y la vista. No tiene logica propia.
 */
(function () {
  "use strict";
  const K = window.Kinemira;
  const raiz = document.getElementById("sesion");
  const plan = JSON.parse(raiz.dataset.plan);
  const vista = new K.VistaPaciente(raiz);
  vista.esqueleto = new K.Esqueleto(document.getElementById("px-esqueleto"), document.getElementById("px-camara"));

  const transporte = new K.Transporte({
    video: document.getElementById("px-camara"),
    canvas: document.getElementById("px-captura"),
    io: window.io,
  });

  // Guia por voz, correccion y refuerzo (HU-18 a HU-20): la voz la fija el kinesiologo en la ficha de la persona (HU-22).
  const voz = new K.Voz({ activa: raiz.dataset.voz === "1" });
  const guia = new K.Guia({ frases: JSON.parse(raiz.dataset.frases), voz, vista });
  const alCuadroVista = vista.alCuadro.bind(vista);
  vista.alCuadro = (datos) => { alCuadroVista(datos); guia.alCuadro(datos); };
  vista.alIniciarSerie = () => guia.reiniciar();
  vista.alCerrarSerie = (resultado) => guia.alCerrarSerie(resultado);
  const alDetenerVista = vista.alDetener.bind(vista);
  vista.alDetener = (vm) => { guia.alCerrar(); alDetenerVista(vm); };
  // El navegador solo deja hablar tras un toque de la persona: el primero habilita la voz.
  raiz.addEventListener("click", () => voz.desbloquear(), { once: true });

  const ejecutor = new K.Ejecutor({
    plan, modo: "autoguiado", transporte, vista,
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
  raiz.addEventListener("click", (ev) => {
    const boton = ev.target.closest("[data-accion]");
    if (boton && acciones[boton.dataset.accion]) acciones[boton.dataset.accion]();
  });

  const video = raiz.querySelector("[data-campo=video]");
  if (video) video.addEventListener("ended", () => ejecutor.videoTerminado());

  // El navegador frena los temporizadores de una pestana en segundo plano: al volver se recalcula con el reloj.
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ejecutor.tick(); });
  // Si se cierra la pagina a medias, la camara y la conexion se cortan (el servidor guarda lo realizado).
  window.addEventListener("pagehide", () => transporte.cerrarTodo());

  ejecutor.empezar();
})();
