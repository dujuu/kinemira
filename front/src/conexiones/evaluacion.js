/*
 * Cableado de la evaluación en tiempo real del kinesiólogo: une la pantalla (VistaEvaluacion.vue) con el transporte de la cámara, la guía
 * por voz y el dibujo del esqueleto. Lo que antes eran escrituras en el DOM aquí es asignar al estado reactivo `ui`, que la pantalla muestra.
 *
 * ARQUITECTURA: getUserMedia() abre la cámara en el navegador (funciona igual en Windows, Linux y macOS y el servidor no toca hardware).
 * Cada cuadro se dibuja en un <canvas> oculto, se codifica a JPEG binario y se envía por WebSocket (Flask-SocketIO); el servidor responde
 * con las coordenadas del esqueleto y las estadísticas del ejercicio. El contador, los ángulos, el estado y las alertas se muestran como
 * HTML/CSS, nítidos a cualquier tamaño.
 */
import { crearOverlay } from "../lib/overlay.js";
import { mensajeDeCamara } from "../lib/errores_camara.js";
import { grabacionDelNavegador } from "../lib/grabacion.js";
import { crearTokenDeSesion, mensajeGuardado, pedirSesionAsignada } from "../lib/evaluacion_presencial.js";

const CLAVE_VOZ = "kinemira.guia_por_voz";

/**
 * @param {object} ui  estado reactivo de la pantalla (lo crea la página)
 * @param {string|null} tokenEvaluacion  sesión ligada a una rutina: el servidor fija el ejercicio y firma un token; sin él es el modo libre
 * @param {object[]} pacientes  los pacientes activos del kinesiólogo (`{id_paciente, nombre_completo}`): con uno elegido en `ui.pacienteId`, el modo
 *        libre deja de serlo y al pulsar «Iniciar» se pide al servidor la sesión de ESE paciente (queda guardada como «presencial»)
 * @param {object} frases  frases de la guía
 * @param {string} urlSesion  de dónde se pide esa sesión asignada (POST JSON)
 * @param {string} urlGrabacion  a dónde se sube el video del ejercicio (solo se graba una sesión ligada a un paciente que lo autorizó)
 * @param {string} csrf  token CSRF de la pantalla, para la subida y para pedir la sesión
 */
export function conectarEvaluacion({ ui, tokenEvaluacion, pacientes = [], frases, urlSesion, urlGrabacion, csrf }) {
  const K = window.Kinemira;
  // Sin https (ni localhost) o en un navegador viejo no existe ``navigator.mediaDevices``: cada uso lo comprueba, y no rompe la pantalla.
  const camaraDisponible = () => Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  // El token de la sesión en curso: el de la rutina (fijo) o el que el servidor firma al pulsar «Iniciar» con un paciente elegido. Sin token
  // es el modo libre y el servidor no guarda nada. Su ciclo de vida (que el de una sesión no pase a la siguiente) está en la lib y tiene sus pruebas.
  const sesion = crearTokenDeSesion({
    tokenFijo: tokenEvaluacion, pacientes,
    pedir: (idPaciente) => pedirSesionAsignada({ fetch: window.fetch.bind(window), url: urlSesion, csrf, idPaciente, tipo: ui.tipo }),
  });
  let iniciando = false;              // `iniciar` espera al servidor y a la cámara: un segundo clic no puede arrancar otra sesión

  const video = document.getElementById("camaraLocal");
  const canvasEntrada = document.getElementById("canvasEntrada");
  const imagenSalida = document.getElementById("imagenProcesada");
  const canvasOverlay = document.getElementById("canvasOverlay");
  const escenarioVideo = document.getElementById("escenarioVideo");
  const marcador = document.getElementById("marcador");
  const flashRep = document.getElementById("flashRep");

  const overlay = crearOverlay({ video, canvasOverlay, obtenerTipo: () => ui.tipo });

  let modoOverlayActivo = true;
  let ultimoCount = 0;                // para detectar cuándo se completa una repetición
  let deteniendo = false;             // evita pedir el acuse dos veces con un doble clic en Detener
  let ultimoAvisoEstado = "";

  // DIAGNÓSTICO: el fps que la cámara negoció (nominal, según el driver) junto al fps real medido por la llegada de
  // respuestas del servidor, para distinguir «la cámara entrega pocos fps» de «el pipeline es el cuello de botella».
  let marcasTiempoFrames = [];

  // MEDICIÓN DE CAUDAL (HT-27): con `?medir=1` en la URL se guarda, por cuadro, cuánto pesó lo enviado y cuánto tardó cada
  // tramo. Solo números: nunca imágenes ni datos del paciente. Al detener se descarga como JSON (y queda en `window.__medicion`).
  const medirCaudal = new URLSearchParams(window.location.search).get("medir") === "1";
  let medicion = [];
  window.__medicion = medicion;
  function descargarMedicion() {
    if (!medirCaudal || !medicion.length) return;
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(new Blob([JSON.stringify({
      cuando: new Date().toISOString(), ejercicio: ui.tipo, muestras: medicion,
    })], { type: "application/json" }));
    enlace.download = `medicion-caudal-${Date.now()}.json`;
    enlace.click();
    URL.revokeObjectURL(enlace.href);
  }

  function fpsMedido() {
    const ahora = performance.now();
    marcasTiempoFrames = marcasTiempoFrames.filter((t) => ahora - t <= 2000);
    if (marcasTiempoFrames.length < 2) return null;
    const ventana = (marcasTiempoFrames[marcasTiempoFrames.length - 1] - marcasTiempoFrames[0]) / 1000;
    return ventana > 0 ? (marcasTiempoFrames.length - 1) / ventana : null;
  }

  /* GUÍA POR VOZ (HU-18 a HU-22). Comparte los módulos de la persona mayor: nucleo/voz.js (cola con prioridad que no encima
   * ni acumula mensajes), guia/interprete.js (qué vale la pena decir) y guia/guia.js. Aquí solo se conectan al panel del
   * profesional, cuyas alertas ya se ven en las insignias. La preferencia se recuerda en este navegador (el box). */
  const voz = new K.Voz({ activa: false });
  const guia = new K.Guia({
    frases: frases, voz,
    vista: { mostrarCorreccion() {}, mostrarRefuerzo() {} },
  });
  voz.activar(ui.voz);

  function detenerVoz() {
    guia.alCerrar();
    ultimoAvisoEstado = "";
  }

  // Lista las cámaras disponibles (webcam integrada, Obsbot USB, etc.). Los `label` reales solo llegan si el navegador ya
  // concedió permiso de cámara antes (si no, vienen vacíos y se muestra «Cámara N» como respaldo).
  async function listarCamaras() {
    let dispositivos;
    try {
      dispositivos = await navigator.mediaDevices.enumerateDevices();
    } catch (err) {
      return;
    }
    const camaras = dispositivos.filter((d) => d.kind === "videoinput");
    const valorPrevio = ui.camaraElegida;
    ui.camaras = camaras.map((cam, i) => ({ id: cam.deviceId, etiqueta: cam.label || `Cámara ${i + 1}` }));
    ui.camaraElegida = camaras.some((c) => c.deviceId === valorPrevio) ? valorPrevio : "";
  }

  // Pide permiso de cámara solo para «desbloquear» los nombres reales de los dispositivos (enumerateDevices() los oculta sin
  // permiso previo) y corta el stream de inmediato: no se ve nada en pantalla.
  async function detectarCamaras() {
    try {
      if (!camaraDisponible()) throw new Error("sin API");
      const permiso = await navigator.mediaDevices.getUserMedia({ video: true });
      permiso.getTracks().forEach((track) => track.stop());
    } catch (err) {
      ui.estadoTexto = mensajeDeCamara(err, camaraDisponible());
      return;
    }
    await listarCamaras();
  }

  async function iniciar() {
    if (iniciando) return;
    iniciando = true;
    try {
      await arrancar();
    } finally {
      iniciando = false;
    }
  }

  async function arrancar() {
    // Guarda de reentrada: `iniciar` es asíncrona (espera el permiso de cámara), así que sin esto un doble clic —o un clic
    // mientras el navegador todavía pide permiso— abriría dos streams y dos sockets.
    if (transporte.stream || transporte.socket) return;
    ui.iniciarDeshabilitado = true;
    deteniendo = false;

    // Con un paciente elegido, el servidor firma la sesión de ESE paciente con el movimiento de ahora (y decide qué ejercicio de la biblioteca es).
    // Si no la da, no se arranca: seguir como modo libre haría creer que el resultado queda en su ficha, y no se guardaría nada.
    try {
      await sesion.preparar(ui.pacienteId);
    } catch (err) {
      ui.estadoTexto = err.message;
      ui.iniciarDeshabilitado = false;
      return;
    }

    // Estado limpio en cada arranque (arregla «detener e iniciar deja la imagen congelada»).
    marcasTiempoFrames = [];
    ultimoCount = 0;
    guia.reiniciar();
    voz.desbloquear();      // este clic de «Iniciar» es el gesto que el navegador exige para poder hablar
    overlay.limpiar();

    // El modo se fija al arrancar (cambia lo que el servidor devuelve por cuadro): con overlay se muestra el <video> local y se
    // dibuja encima; sin overlay se muestra el <img> con el frame anotado que manda el servidor.
    modoOverlayActivo = ui.overlay;
    overlay.fijarActivo(modoOverlayActivo);
    ui.modoOverlay = modoOverlayActivo;

    let ajustes;
    try {
      ajustes = await transporte.abrirCamara({ deviceId: ui.camaraElegida || undefined });
    } catch (err) {
      transporte.cerrarCamara();          // si el flujo llegó a abrirse y falló después (p. ej. al reproducir), no deja la guarda de reentrada puesta
      ui.estadoTexto = mensajeDeCamara(err, camaraDisponible());
      ui.iniciarDeshabilitado = false;
      return;
    }
    // Con el permiso concedido, refresca el selector con los nombres reales por si no se alcanzó a pulsar «Detectar cámaras».
    listarCamaras();

    // DIAGNÓSTICO: lo que la cámara realmente entregó (no necesariamente lo pedido con «ideal»).
    marcasTiempoFrames = [];
    const fpsNominal = ajustes.frameRate ? Math.round(ajustes.frameRate) : "?";
    ui.diagnostico = `Cámara: ${ajustes.width ?? "?"}x${ajustes.height ?? "?"} @ ${fpsNominal} fps (nominal) — midiendo fps real...`;

    medicion = [];
    window.__medicion = medicion;
    transporte.conectar();

    // El bucle de repintado corre mientras dure la sesión: mantiene el esqueleto alineado al redimensionar o entrar a pantalla completa.
    overlay.iniciarBucle();

    ui.iniciarDeshabilitado = true;
    ui.activa = true;
  }

  function repetirAnimacion(elemento, clase) {
    elemento.classList.remove(clase);
    void elemento.offsetWidth;        // fuerza reflow para poder repetir la animación
    elemento.classList.add(clase);
  }

  // Lo que el transporte avisa, traducido a lo que muestra esta pantalla.
  function alRecibirCuadro(data, meta) {
    if (modoOverlayActivo) {
      // Solo llegan coordenadas; el video que se ve es el <video> local, que no depende del servidor para avanzar.
      overlay.actualizar(data.landmarks, data);
    } else if (data.image) {
      // Modo comparación: llega el frame anotado como binario. Se libera la URL anterior; si no, cada frame deja una URL de
      // objeto viva en memoria (fuga progresiva en una sesión larga).
      const blob = data.image instanceof Blob ? data.image : new Blob([data.image], { type: "image/jpeg" });
      const urlAnterior = imagenSalida.src;
      imagenSalida.src = URL.createObjectURL(blob);
      if (urlAnterior && urlAnterior.startsWith("blob:")) URL.revokeObjectURL(urlAnterior);
    }
    actualizarPanel(data);
    actualizarAlertas(data);

    // DIAGNÓSTICO: fps real de punta a punta (captura + red + servidor) y a qué tramo pertenece el tiempo.
    marcasTiempoFrames.push(meta.llegada);
    if (medirCaudal) {
      const { image, ...resto } = data;
      medicion.push({
        t_ms: Math.round(meta.llegada),
        bytes_subida: meta.bytesSubida,
        bytes_bajada: (image ? image.size ?? image.byteLength ?? 0 : 0) + JSON.stringify(resto).length,
        captura_ms: Math.round(meta.capturaMs * 10) / 10,
        ciclo_ms: Math.round(meta.cicloMs * 10) / 10,
        backend_ms: data.tiempo_backend_ms ?? null,
        camara: `${canvasEntrada.width}x${canvasEntrada.height}`,
        calidad: transporte.calidadJpeg,
        en_vuelo: transporte.enVueloMax,
      });
      window.__calidadJpeg = transporte.calidadJpeg;
    }
    const fps = fpsMedido();
    const config = transporte.ajustesCamara();
    const fpsNominal = config.frameRate ? Math.round(config.frameRate) : "?";
    let texto = `Cámara: ${config.width ?? "?"}x${config.height ?? "?"} @ ${fpsNominal} fps (nominal) — `;
    texto += fps !== null ? `${fps.toFixed(1)} fps reales` : "midiendo fps real...";
    if (typeof data.tiempo_backend_ms === "number" && meta.inicioCicloMs) {
      const otros = Math.max(0, meta.cicloMs - meta.capturaMs - data.tiempo_backend_ms);
      texto += ` (captura navegador ${meta.capturaMs.toFixed(0)}ms · backend ${data.tiempo_backend_ms.toFixed(0)}ms · red/otros ${otros.toFixed(0)}ms)`;
    }
    ui.diagnostico = texto;
  }

  const transporte = new K.Transporte({
    video,
    canvas: canvasEntrada,
    // Solo se graba si el servidor da un ticket al iniciar la sesión, y solo lo da con un token de un paciente que autorizó el video: el modo
    // libre (sin paciente, sin token) nunca lo recibe. La grabación es por cuenta del transporte y nunca toca los cuadros que van al análisis.
    grabacion: grabacionDelNavegador(urlGrabacion, csrf),
    payloadIniciar: () => ({
      token: sesion.token || undefined,
      tipo_ejercicio: ui.tipo,
      usar_filtro: ui.filtro,
      modo_overlay: modoOverlayActivo,
    }),
    hooks: {
      onCamaraPerdida() {
        // Se corta la sesión de forma ordenada y se avisa (si no, los cuadros quedarían congelados).
        detener().then(() => {
          ui.estadoTexto = "La cámara se desconectó. Vuelve a elegirla y presiona Iniciar.";
          listarCamaras();
        });
      },
      onConectado() { ui.estadoTexto = "Conectado. Iniciando sesión de ejercicio..."; },
      onSesionLista() { ui.estadoTexto = "Evaluando..."; },
      onGrabando(activo) { ui.grabando = Boolean(activo); },
      onErrorSesion(data) { ui.estadoTexto = "Error: " + data.mensaje; },
      onErrorFrame(data) { ui.estadoTexto = "Aviso: " + data.mensaje; },
      onFrame: alRecibirCuadro,
      onDesconexion() { ui.estadoTexto = "Desconectado"; },
      onReconectando() { ui.estadoTexto = "Conexión perdida, reconectando..."; },
    },
  });

  // Semáforo del estado de la máquina L5/L6, para leer de un vistazo si el sistema está contando o esperando algo de la persona.
  // «persona_perdida» (los ~15 cuadros de gracia de L5) viaja con `detectado: false`: se mira el estado ANTES que `detectado`,
  // o quedaría rojo igual que «nunca se detectó a nadie» y se perdería la distinción que L5 existe para dar.
  function claseSemaforo(data) {
    switch (data.estado_sesion) {
      case "contando": return "verde";
      case "validando_postura":
      case "persona_perdida": return "amarillo";
      case "sin_persona": return "rojo";
      default: return data.detectado ? "verde" : "rojo"; // modo debug (sin estado_sesion)
    }
  }

  // Marcador de repeticiones con realce al sumar, semáforo de estado, barra del ángulo y guía por voz.
  function actualizarPanel(data) {
    const count = typeof data.count === "number" ? data.count : 0;
    ui.contador = count;
    ui.unidadCuenta = data.unidad_cuenta || "repeticiones";
    if (count > ultimoCount) {
      // Refuerzo positivo al completar una repetición: pulso del marcador y destello verde (el número lo dice la guía).
      repetirAnimacion(marcador, "pulso");
      repetirAnimacion(flashRep, "on");
    }
    ultimoCount = count;
    guia.alCuadro(data);

    const angulo = data.angulo_cadera ?? data.angulo_codo ?? data.angulo_rodilla ?? data.angulo_principal;
    if (data.detectado && typeof angulo === "number") {
      ui.angulo = angulo;
      ui.gauge = Math.max(0, Math.min(100, (angulo / 180) * 100));
    } else {
      ui.angulo = "-";
      ui.gauge = 0;
    }

    // `mensaje` lo arma el servidor según el estado de la sesión. Está en una región aria-live: Vue solo toca el DOM si el
    // texto cambió, así que el lector de pantalla no lo repite en cada cuadro.
    ui.estadoTexto = data.detectado
      ? (data.mensaje || "Persona detectada")
      : (data.mensaje || "No se detecta a la persona en cámara");
    ui.semaforo = claseSemaforo(data);

    // Sin persona en cuadro la guía no interpreta nada: el aviso de estado se dice una vez por cambio.
    if (!data.detectado && data.mensaje && data.mensaje !== ultimoAvisoEstado) {
      ultimoAvisoEstado = data.mensaje;
      voz.decir(data.mensaje, { clase: "CORRECCION" });
    } else if (data.detectado) {
      ultimoAvisoEstado = "";
    }
  }

  // Insignias de alerta a partir de los campos de cada `frame_procesado`: asimetría, movimiento brusco, repetición
  // incompleta, errores de forma (Aporte A) y aviso de varias personas (L5).
  function actualizarAlertas(data) {
    const insignias = [];
    if (data.alerta_asimetria) {
      const valor = data.asimetria_cadera ?? data.asimetria_codo;
      insignias.push({ clase: "bg-danger", texto: `Asimetría: ${valor}°` });
    }
    if (data.movimiento_brusco) insignias.push({ clase: "bg-warning text-dark", texto: "Movimiento brusco" });
    if (data.repeticion_incompleta) insignias.push({ clase: "bg-warning text-dark", texto: "Última repetición incompleta" });
    (data.errores_forma || []).forEach((e) => {
      if (e.alerta) insignias.push({ clase: "bg-danger", texto: e.mensaje });
    });
    if (data.multiples_personas) insignias.push({ clase: "bg-info text-dark", texto: "Más de una persona; se evalúa a la más cercana" });
    ui.alertas = insignias;
  }

  // Cierra la sesión: si está ligada a una rutina, antes pide al servidor que guarde el resultado y espera su acuse
  // (máx. 2 s; si no llega, la desconexión lo guarda igual).
  async function detener() {
    if (deteniendo) return;
    if (sesion.token && transporte.conectado) {
      deteniendo = true;
      const { error, respuesta } = await transporte.finalizarSesion();
      cerrarLocal();
      if (!error && respuesta && respuesta.mensaje) ui.estadoTexto = mensajeGuardado(respuesta, pacientes, ui.pacienteId);
      return;
    }
    cerrarLocal();
  }

  function cerrarLocal() {
    descargarMedicion();
    // Conexión y cámara; el transporte deja limpio todo su estado de envío.
    transporte.cerrarTodo();
    // Además de liberar el blob, se quita la imagen: si solo se revocaba la URL, el último frame de la sesión anterior seguía
    // visible y parecía que la cámara seguía «pegada» en esa imagen.
    if (imagenSalida.src && imagenSalida.src.startsWith("blob:")) URL.revokeObjectURL(imagenSalida.src);
    imagenSalida.removeAttribute("src");
    // Se corta el bucle de repintado y se limpia el esqueleto: si no, quedaría dibujado el último esqueleto sobre un video apagado.
    overlay.detenerBucle();
    overlay.limpiar();
    detenerVoz();
    ultimoCount = 0;
    ui.iniciarDeshabilitado = false;
    ui.activa = false;
    ui.grabando = false;
    ui.estadoTexto = "Detenido";
    ui.semaforo = "gris";
    ui.gauge = 0;
    ui.angulo = "-";
    ui.alertas = [];
    ui.diagnostico = "";
    marcasTiempoFrames = [];
  }

  // Modo paciente: el escenario completo (video + esqueleto + marcador) a pantalla completa, con las tipografías agrandadas
  // por CSS para que la persona mayor pueda leer el contador y las indicaciones desde lejos.
  function alternarPantallaCompleta() {
    if (document.fullscreenElement) {
      document.exitFullscreen();
    } else if (escenarioVideo.requestFullscreen) {
      escenarioVideo.requestFullscreen().catch(() => {
        ui.estadoTexto = "El navegador no permitió pantalla completa.";
      });
    }
  }

  // Refresca la lista si se conecta/desconecta una cámara (p. ej. enchufar la Obsbot) con la página ya abierta.
  if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener("devicechange", listarCamaras);
  }
  // Al cerrar la pestaña no se pide el acuse (la página se va antes de que llegue): se corta la conexión y el servidor guarda
  // lo realizado como «desconexion», siempre igual.
  window.addEventListener("beforeunload", cerrarLocal);
  listarCamaras();

  return {
    iniciar, detener, detectarCamaras, alternarPantallaCompleta,
    cambioFiltro: (activo) => transporte.emitir("toggle_filtro", { activo }),
    cambioVoz: (activa) => {
      voz.activar(activa);                    // en vivo: no reinicia la sesión ni pierde el contador
      try { localStorage.setItem(CLAVE_VOZ, activa ? "1" : "0"); } catch (e) { /* no se recuerda */ }
      if (!activa) detenerVoz();              // al apagarla en medio de una frase hay que cortarla
    },
  };
}
