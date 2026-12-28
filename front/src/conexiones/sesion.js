/*
 * Cableado de la pantalla de sesión de la persona mayor: une el plan que entrega el servidor con el transporte de la cámara, el
 * ejecutor y la vista (VistaSesion.vue). No tiene lógica propia. El núcleo (máquina, ejecutor, transporte, guía, voz y esqueleto) sigue
 * siendo JavaScript sin compilar y se carga antes como scripts normales: se toma de `window.Kinemira`.
 */
import { grabacionDelNavegador } from "../lib/grabacion.js";

export function conectarSesion({ vista, plan, frases, voz: vozActiva, ayudas = {}, urlToken, urlPaso, urlGrabacion, csrf }) {
  const K = window.Kinemira;
  const raiz = document.getElementById("sesion");
  vista.conectarEsqueleto(new K.Esqueleto(document.getElementById("px-esqueleto"), document.getElementById("px-camara")));

  const transporte = new K.Transporte({
    video: document.getElementById("px-camara"),
    canvas: document.getElementById("px-captura"),
    io: window.io,
    // La pantalla de la persona mayor usa SU sesión (cookie propia) y no la del personal, aunque compartan navegador (app/zonas.py).
    opcionesIo: { query: { zona: "paciente" } },
    // Si la persona autorizó el video, el servidor manda un ticket con cada serie y el transporte la graba y la sube; si no, no hace nada.
    grabacion: grabacionDelNavegador(urlGrabacion, csrf),
  });

  // Guía por voz, corrección y refuerzo (HU-18 a HU-20): la voz la fija el kinesiólogo en la ficha de la persona (HU-22).
  // El perfil sensorial (``ayudas``) solo AÑADE: con visión y audición normales todo lo de abajo queda apagado y esto es lo de siempre.
  const voz = new K.Voz({ activa: Boolean(vozActiva), velocidad: ayudas.velocidad_voz || undefined });
  const guia = new K.Guia({ frases, voz, vista, encuadre: ayudas.guia_encuadre && K.Encuadre ? new K.Encuadre() : null });
  let fase = null;
  let pantallaEncendida = null;   // «wake lock»: mientras dura la sesión la pantalla no se apaga sola
  // En tabletas y teléfonos la pantalla se apaga a los pocos segundos sin tocarla y, al apagarse, la cámara se corta: la persona hace
  // el ejercicio de pie, lejos del aparato, y al volver no hay nada. Se pide que no se apague; si el navegador no lo permite, no pasa nada.
  async function mantenerPantalla(activa) {
    try {
      if (!activa) {
        if (pantallaEncendida) { const candado = pantallaEncendida; pantallaEncendida = null; await candado.release(); }
        return;
      }
      if (pantallaEncendida || !navigator.wakeLock || document.hidden) return;
      pantallaEncendida = await navigator.wakeLock.request("screen");
      pantallaEncendida.addEventListener("release", () => { pantallaEncendida = null; });
    } catch (e) { pantallaEncendida = null; }
  }
  let lectura = "";           // lo último que se leyó (o se intentó leer) al presentar el ejercicio
  // Quien no ve: al presentar cada ejercicio se lee entero (número, nombre, cuánto hacer, pasos y cómo empezar) y, al empezar, se corta.
  function alCambiarFase(vm) {
    if (vm.fase === fase) return;
    fase = vm.fase;
    mantenerPantalla(fase !== "terminada" && fase !== "detenida");
    if (!ayudas.leer_instrucciones || !K.Lectura) return;
    if (fase === "video") {
      setTimeout(() => ejecutor.saltarVideo(), 0);     // el video no le sirve a quien no ve (y no tiene que buscar el botón para saltarlo)
    } else if (fase === "presentando") {
      lectura = K.Lectura.textoDelEjercicio(vm, frases);
      guia.leer(lectura);
    } else if (fase === "ejecutando") {
      voz.detener();                                  // el ejercicio empieza: ya no se lee, la cuenta ocupa la voz
    }
  }
  const vistaConGuia = {
    render: (vm) => { vista.render(vm); alCambiarFase(vm); },
    error: (texto) => vista.error(texto),
    alConexion: (lenta) => vista.alConexion(lenta),
    alCorte: (estado) => vista.alCorte(estado),
    alGrabar: (activo) => vista.alGrabar(activo),
    alCuadro: (datos) => { vista.alCuadro(datos); guia.alCuadro(datos); },
    alIniciarSerie: () => guia.reiniciar(),
    // «Ver ejemplo»: se corta lo que se esté diciendo y, al seguir, la guía arranca de cero (sin corregir con datos viejos).
    alPausar: () => voz.detener(),
    alReanudar: () => guia.reiniciar(),
    alCerrarSerie: (resultado) => guia.alCerrarSerie(resultado),
    alTerminar: (vm) => vista.alTerminar(vm),
    alDetener: (vm) => { guia.alCerrar(); vista.alDetener(vm); },
    alInterrumpir: (codigo, vm) => { guia.alCerrar(); vista.alInterrumpir(codigo, vm); },
  };
  // El navegador solo deja hablar tras un toque de la persona: el primero habilita la voz.
  raiz.addEventListener("click", () => voz.desbloquear(), { once: true });

  const ejecutor = new K.Ejecutor({ plan, modo: "autoguiado", transporte, vista: vistaConGuia, urlToken, urlPaso, csrf });

  // Quien no ve y no usa un lector de pantalla no puede buscar el botón: un toque en la pantalla o Enter/espacio empiezan el ejercicio y
  // Escape lo detiene. Solo con las ayudas encendidas, y nunca sobre un botón o enlace (que ya hacen lo suyo y se dispararían dos veces).
  // Si el navegador aún no deja hablar (no hubo un primer gesto), ese primer toque solo habilita la voz y repite la lectura: así no
  // se empieza sin haber oído cómo se hace.
  if (ayudas.manejo_sin_pantalla) {
    const esControl = (el) => Boolean(el && el.closest && el.closest("button, a, input, select, textarea, video"));
    const empezarOLeer = () => {
      if (fase !== "presentando") return;
      if (voz.bloqueada) { voz.desbloquear(); guia.leer(lectura); return; }
      ejecutor.comenzar();
    };
    raiz.addEventListener("click", (e) => { if (!esControl(e.target)) empezarOLeer(); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && fase && fase !== "terminada" && fase !== "detenida") { ejecutor.detener(); return; }
      if ((e.key === "Enter" || e.key === " ") && !esControl(e.target)) { e.preventDefault(); empezarOLeer(); }
    });
  }

  const acciones = {
    "empezar": () => ejecutor.comenzar(),
    "saltar-video": () => ejecutor.saltarVideo(),
    "termine": () => ejecutor.termine(),
    "ver-ejemplo": () => ejecutor.pausar(),
    "pausa": () => ejecutor.pausar(),
    "guardar-otra-vez": () => ejecutor.reintentarGuardar(),
    "reanudar": () => ejecutor.reanudar(),
    "mas-tiempo": () => ejecutor.masTiempo(),
    "detener": () => ejecutor.detener(),
  };

  // El navegador frena los temporizadores de una pestaña en segundo plano: al volver se recalcula con el reloj. También puede dejar
  // detenido el video de la cámara (sobre todo en teléfonos): se le pide seguir, o la cuenta se queda congelada sin avisar.
  // Un ejercicio de tiempo se cuenta solo: si la persona sale de la pantalla se pausa, y al volver decide si sigue. Si no, quedaria hecho
  // aunque hubiera dejado el aparato. (Primero se pone al dia el reloj: lo que ya se cumplio, vale.)
  document.addEventListener("visibilitychange", async () => {
    if (document.hidden) {
      await ejecutor.tick();
      const vm = ejecutor.vm;
      if (vm.fase === "ejecutando" && vm.paso && vm.paso.tipo === "tiempo") ejecutor.pausar();
      return;
    }
    ejecutor.tick();
    mantenerPantalla(fase !== null && fase !== "terminada" && fase !== "detenida");      // el navegador suelta el candado al ocultar la pestaña
    const camara = document.getElementById("px-camara");
    if (camara && camara.srcObject && camara.paused && typeof camara.play === "function") camara.play().catch(() => {});
  });
  // Si se cierra la página a medias, la cámara y la conexión se cortan (el servidor guarda lo realizado).
  window.addEventListener("pagehide", () => transporte.cerrarTodo());
  // «Atrás» o «Adelante» pueden devolver la pantalla tal como estaba (copia del navegador) pero con la cámara y la conexión ya cortadas
  // por el «pagehide» de arriba: se vería el ejercicio congelado. Se vuelve a pedir la página: el servidor retoma donde iba la persona.
  window.addEventListener("pageshow", (evento) => { if (evento.persisted) window.location.reload(); });

  ejecutor.empezar();
  return { accion: (nombre) => acciones[nombre] && acciones[nombre](), videoTerminado: () => ejecutor.videoTerminado() };
}
