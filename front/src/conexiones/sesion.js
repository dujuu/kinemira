/*
 * Cableado de la pantalla de sesión de la persona mayor: une el plan que entrega el servidor con el transporte de la cámara, el
 * ejecutor y la vista (VistaSesion.vue). No tiene lógica propia. El núcleo (máquina, ejecutor, transporte, guía, voz y esqueleto) sigue
 * siendo JavaScript sin compilar y se carga antes como scripts normales: se toma de `window.Kinemira`.
 */
export function conectarSesion({ vista, plan, frases, voz: vozActiva, urlToken, urlPaso, csrf }) {
  const K = window.Kinemira;
  const raiz = document.getElementById("sesion");
  vista.conectarEsqueleto(new K.Esqueleto(document.getElementById("px-esqueleto"), document.getElementById("px-camara")));

  const transporte = new K.Transporte({
    video: document.getElementById("px-camara"),
    canvas: document.getElementById("px-captura"),
    io: window.io,
  });

  // Guía por voz, corrección y refuerzo (HU-18 a HU-20): la voz la fija el kinesiólogo en la ficha de la persona (HU-22).
  const voz = new K.Voz({ activa: Boolean(vozActiva) });
  const guia = new K.Guia({ frases, voz, vista });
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

  const ejecutor = new K.Ejecutor({ plan, modo: "autoguiado", transporte, vista: vistaConGuia, urlToken, urlPaso, csrf });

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
  return { accion: (nombre) => acciones[nombre] && acciones[nombre](), videoTerminado: () => ejecutor.videoTerminado() };
}
