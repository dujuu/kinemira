/*
 * Cableado de la sesión supervisada (HU-17): el kinesiólogo conduce la MISMA cápsula que hace la persona mayor sola, con el mismo ejecutor,
 * pero con los controles en su mano y el detalle técnico que a la persona no se le muestra (VistaSupervision.vue). El resultado se
 * guarda igual, marcado como «supervisado».
 */
export function conectarSupervision({ vista, plan, frases, vozActiva, urlToken, urlPaso, urlVoz, csrf }) {
  const K = window.Kinemira;
  const raiz = document.getElementById("supervision");

  // Guía por voz (HU-18 a HU-22): el interruptor cambia en vivo, sin reiniciar ni perder el conteo, y queda guardado en la ficha.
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

  async function cambiarVoz(activa) {
    voz.activar(activa);
    try {
      const r = await fetch(urlVoz, {
        method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({ activa }),
      });
      if (!r.ok) throw new Error("voz");
    } catch (e) {
      vista.error("La voz cambió ahora, pero no pudimos guardar la preferencia.");
    }
  }
  raiz.addEventListener("click", () => voz.desbloquear(), { once: true });

  const transporte = new K.Transporte({ video: document.getElementById("camaraLocal"), canvas: document.getElementById("canvasEntrada"), io: window.io });
  const ejecutor = new K.Ejecutor({ plan, modo: "supervisado", transporte, vista: vistaConGuia, urlToken, urlPaso, csrf });

  const acciones = {
    "empezar": () => ejecutor.empezar(), "comenzar": () => ejecutor.comenzar(), "saltar-video": () => ejecutor.saltarVideo(),
    "termine": () => ejecutor.termine(), "mas-tiempo": () => ejecutor.masTiempo(), "saltar-paso": () => ejecutor.saltarPaso(),
    "detener": () => ejecutor.detener(), "guardar-otra-vez": () => ejecutor.reintentarGuardar(),
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ejecutor.tick(); });
  window.addEventListener("pagehide", () => transporte.cerrarTodo());
  vista.render(ejecutor.vm);
  return { accion: (nombre) => acciones[nombre] && acciones[nombre](), videoTerminado: () => ejecutor.videoTerminado(), cambiarVoz };
}
