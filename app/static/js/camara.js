/*
 * Captura de cámara en el navegador para la retroalimentación en tiempo
 * real de Adult-Trainer.
 *
 * ARQUITECTURA: getUserMedia() es la API estándar del navegador para
 * acceder a la cámara — funciona igual en Windows, Linux y macOS sin
 * depender de drivers o backends del sistema operativo, y sin que el
 * servidor (que puede correr en un contenedor Docker) necesite tocar
 * hardware de cámara. Cada frame se dibuja en un <canvas> oculto, se
 * codifica a JPEG binario (Blob, no base64 — ver enviarFrame) y se envía al
 * backend por WebSocket (Flask-SocketIO). El backend responde con el frame
 * ya anotado (esqueleto,
 * flechas y decoraciones heredadas dibujadas con OpenCV) más las
 * estadísticas del ejercicio en JSON. MEJORA VISUAL: el contador, los
 * ángulos, el mensaje de estado y las alertas (asimetría, calidad, forma)
 * ya NO se dibujan sobre los píxeles del video (se veían mal: fuente
 * bitmap de OpenCV sin antialiasing, con artefactos de compresión JPEG
 * alrededor) — se muestran acá como HTML/CSS, nítidos a cualquier tamaño.
 */
(function () {
  const video = document.getElementById("camaraLocal");
  const canvasEntrada = document.getElementById("canvasEntrada");
  const imagenSalida = document.getElementById("imagenProcesada");
  const selectorEjercicio = document.getElementById("selectorEjercicio");
  // Sesión ligada a una rutina: el servidor fija el ejercicio y firma un token; el
  // navegador solo lo reenvía. Sin esto es el modo libre (no se asocia a nadie).
  const configuracionCamara = document.getElementById("configuracionCamara");
  const tokenEvaluacion = configuracionCamara ? configuracionCamara.dataset.token : null;
  const tipoFijo = Boolean(tokenEvaluacion);
  const selectorCamara = document.getElementById("selectorCamara");
  const botonActualizarCamaras = document.getElementById("botonActualizarCamaras");
  const checkboxFiltro = document.getElementById("checkboxFiltro");
  const botonIniciar = document.getElementById("botonIniciar");
  const botonDetener = document.getElementById("botonDetener");
  const contadorTexto = document.getElementById("contadorTexto");
  const anguloTexto = document.getElementById("anguloTexto");
  const estadoTexto = document.getElementById("estadoTexto");
  const alertasContenedor = document.getElementById("alertasContenedor");
  const diagnosticoCamaraTexto = document.getElementById("diagnosticoCamaraTexto");
  const canvasOverlay = document.getElementById("canvasOverlay");
  const escenarioVideo = document.getElementById("escenarioVideo");
  const checkboxOverlay = document.getElementById("checkboxOverlay");
  const checkboxVoz = document.getElementById("checkboxVoz");
  const botonPantallaCompleta = document.getElementById("botonPantallaCompleta");
  const semaforoEstado = document.getElementById("semaforoEstado");
  const gaugeAngulo = document.getElementById("gaugeAngulo");
  const marcador = document.getElementById("marcador");
  const flashRep = document.getElementById("flashRep");

  // OPTIMIZACIÓN DE FLUIDEZ: techo de FPS de envío, no una tasa fija. Antes
  // se enviaba con un `setInterval` fijo a 10 fps sin importar qué tan rápido
  // respondiera el backend, desperdiciando margen (medido: el backend
  // procesa un frame de 640x480 en ~50ms, o sea soporta ~19 fps). Ahora el
  // siguiente frame se programa apenas llega la respuesta del anterior
  // (ver "frame_procesado" más abajo), así la tasa real se adapta sola a lo
  // que el backend/red puedan sostener en cada momento — más fluido cuando
  // hay margen, sin acumular atraso cuando no lo hay.
  const FPS_MAX_ENVIO = 24;
  const INTERVALO_MINIMO_MS = 1000 / FPS_MAX_ENVIO;
  const ctx = canvasEntrada.getContext("2d");
  const ctxOverlay = canvasOverlay.getContext("2d");

  // Conexiones del esqueleto BlazePose (33 landmarks), la misma lista que
  // usa el backend en POSE_CONNECTIONS (app/functions.py) — se replica acá
  // porque ahora el dibujo del esqueleto ocurre en el navegador.
  const CONEXIONES = [
    [0, 1], [1, 2], [2, 3], [3, 7], [0, 4], [4, 5], [5, 6], [6, 8],
    [9, 10],
    [11, 12], [11, 13], [13, 15], [15, 17], [15, 19], [15, 21], [17, 19],
    [12, 14], [14, 16], [16, 18], [16, 20], [16, 22], [18, 20],
    [11, 23], [12, 24], [23, 24],
    [23, 25], [25, 27], [27, 29], [29, 31], [27, 31],
    [24, 26], [26, 28], [28, 30], [30, 32], [28, 32],
  ];

  // Articulaciones que cada ejercicio destaca (las mismas que el backend
  // resaltaba con círculos grandes y líneas gruesas): sentadilla = cadera,
  // rodilla y hombro; flexión = hombro, codo y muñeca; sit-to-stand usa la
  // misma cadera/rodilla/hombro que sentadilla (mismo ángulo, ver
  // _procesar_sit_to_stand en app/functions.py); extensión de rodilla no
  // necesita hombros (ver _procesar_knee_extension).
  const JOINTS_DESTACADOS = {
    squat: [11, 12, 23, 24, 25, 26],
    pushup: [11, 12, 13, 14, 15, 16],
    sit_to_stand: [11, 12, 23, 24, 25, 26],
    knee_extension: [23, 24, 25, 26, 27, 28],
    dibujar_articulaciones: [],
  };
  // Segmentos gruesos por ejercicio (los que el backend pintaba con grosor 20).
  const SEGMENTOS_PRINCIPALES = {
    squat: [[23, 25], [24, 26], [11, 23], [12, 24]],
    pushup: [[11, 13], [13, 15], [12, 14], [14, 16]],
    sit_to_stand: [[23, 25], [24, 26], [11, 23], [12, 24]],
    knee_extension: [[23, 25], [24, 26], [25, 27], [26, 28]],
    dibujar_articulaciones: [],
  };
  // Articulación donde se dibuja el arco del ángulo principal (reemplaza las
  // cv.ellipse rellenas del backend): rodillas para sentadilla y extensión
  // de rodilla (mismo ángulo, mismo arco), codos para flexión, cadera para
  // sit-to-stand. Cada entrada es [articulacion, vecinoA, vecinoB].
  const ARCOS_ANGULO = {
    squat: [[25, 23, 27], [26, 24, 28]],
    pushup: [[13, 11, 15], [14, 12, 16]],
    sit_to_stand: [[23, 11, 25], [24, 12, 26]],
    knee_extension: [[25, 23, 27], [26, 24, 28]],
    dibujar_articulaciones: [],
  };

  const VISIBILIDAD_MINIMA = 0.5; // igual criterio que el backend

  let landmarksActuales = null;
  let infoActual = {};
  let animacionOverlay = null;
  let modoOverlayActivo = true;
  let ultimoCount = 0; // para detectar cuándo se completa una repetición

  let socket = null;
  let stream = null;
  let temporizadorSiguienteFrame = null;
  let enviandoFrame = false;
  let ultimoEnvioTs = 0;
  let cicloInicioMs = 0; // antes de dibujar/codificar el frame en el cliente

  // DIAGNÓSTICO: distintas cámaras (webcam integrada vs. Obsbot, etc.)
  // pueden tener un techo de fps muy distinto por hardware (sensor, óptica,
  // ISP propio) o por condiciones de luz (una webcam barata alarga el
  // tiempo de exposición con poca luz y baja el fps solo, algo que ninguna
  // constraint de getUserMedia puede forzar a cambiar). Este contador
  // muestra el fps que la cámara negoció (nominal, según el driver) junto
  // al fps real medido por la llegada de respuestas del backend, para poder
  // distinguir "la cámara entrega pocos fps" de "el pipeline es el
  // cuello de botella" en vez de adivinar.
  let marcasTiempoFrames = [];

  // MEDICIÓN DE CAUDAL (HT-27): con `?medir=1` en la URL se guarda, por cuadro, cuánto pesó lo
  // enviado y cuánto tardó cada tramo. Solo números: nunca imágenes ni datos del paciente. Al
  // detener se descarga como JSON (también queda en `window.__medicion`).
  const medirCaudal = new URLSearchParams(window.location.search).get("medir") === "1";
  let medicion = [];
  let medicionBytesEnvio = 0;
  window.__medicion = medicion;
  function descargarMedicion() {
    if (!medirCaudal || !medicion.length) return;
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(new Blob([JSON.stringify({
      cuando: new Date().toISOString(), ejercicio: selectorEjercicio.value, muestras: medicion,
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

  /* ------------------------------------------------------------------
   * OVERLAY EN EL NAVEGADOR
   *
   * El backend dejó de devolver el frame anotado como JPEG (~148KB) y ahora
   * manda solo las coordenadas normalizadas de los 33 landmarks (~1KB, ver
   * `_serializar_landmarks` en app/functions.py). Eso permite mostrar el
   * <video> local directamente —que corre a los fps nativos de la cámara, sin
   * esperar al servidor— y dibujar el esqueleto encima en un canvas.
   *
   * El esqueleto va tan atrasado como tarde el backend (~100ms), pero el
   * VIDEO ya no: antes toda la imagen avanzaba al ritmo del backend (~10 fps
   * a tirones), ahora se ve fluido y solo el trazo del esqueleto va un paso
   * atrás. Además el dibujo es vectorial: nítido a cualquier tamaño, sin los
   * artefactos de compresión JPEG que tenía el dibujo hecho con OpenCV.
   * ------------------------------------------------------------------ */

  // El <video> se muestra con `object-fit: contain`, así que si la cámara no
  // tiene la misma proporción que el escenario quedan bandas a los lados. El
  // overlay tiene que replicar exactamente esa geometría o el esqueleto
  // quedaría corrido respecto del cuerpo.
  function geometriaVideo() {
    const vw = video.videoWidth;
    const vh = video.videoHeight;
    const cw = canvasOverlay.clientWidth;
    const ch = canvasOverlay.clientHeight;
    if (!vw || !vh || !cw || !ch) return null;
    const escala = Math.min(cw / vw, ch / vh);
    const dw = vw * escala;
    const dh = vh * escala;
    return { offX: (cw - dw) / 2, offY: (ch - dh) / 2, dw, dh };
  }

  // El canvas se dimensiona en píxeles físicos (devicePixelRatio) para que
  // las líneas no se vean borrosas en pantallas HiDPI, pero se dibuja en
  // coordenadas CSS gracias al setTransform.
  function ajustarCanvasOverlay() {
    const dpr = window.devicePixelRatio || 1;
    const w = canvasOverlay.clientWidth;
    const h = canvasOverlay.clientHeight;
    if (!w || !h) return false;
    const anchoFisico = Math.round(w * dpr);
    const altoFisico = Math.round(h * dpr);
    if (canvasOverlay.width !== anchoFisico || canvasOverlay.height !== altoFisico) {
      canvasOverlay.width = anchoFisico;
      canvasOverlay.height = altoFisico;
    }
    ctxOverlay.setTransform(dpr, 0, 0, dpr, 0, 0);
    return true;
  }

  function colorEstado(info) {
    if (info.alerta_forma) return "#dc3545";
    if (info.estado_sesion === "contando") return "#28d17c";
    if (info.estado_sesion === "validando_postura") return "#ffc107";
    return "#8ab4f8";
  }

  // Sector circular en la articulación, equivalente a las cv.ellipse
  // rellenas que dibujaba el backend para señalar el ángulo medido.
  function dibujarArcoAngulo(p, a, b, radio, color) {
    const a1 = Math.atan2(a.y - p.y, a.x - p.x);
    const a2 = Math.atan2(b.y - p.y, b.x - p.x);
    let delta = a2 - a1;
    while (delta <= -Math.PI) delta += 2 * Math.PI;
    while (delta > Math.PI) delta -= 2 * Math.PI;
    ctxOverlay.beginPath();
    ctxOverlay.moveTo(p.x, p.y);
    ctxOverlay.arc(p.x, p.y, radio, a1, a1 + delta, delta < 0);
    ctxOverlay.closePath();
    ctxOverlay.fillStyle = color;
    ctxOverlay.globalAlpha = 0.35;
    ctxOverlay.fill();
    ctxOverlay.globalAlpha = 1;
  }

  // Flecha de dirección en la esquina, equivalente a la cv.arrowedLine del
  // backend: verde hacia abajo = "baja", roja hacia arriba = "sube".
  function dibujarFlechaDireccion(geo, haciaAbajo, escala) {
    const x = geo.offX + geo.dw - 55 * escala;
    const yA = geo.offY + 35 * escala;
    const yB = geo.offY + 120 * escala;
    const desde = haciaAbajo ? yA : yB;
    const hasta = haciaAbajo ? yB : yA;
    const dir = haciaAbajo ? 1 : -1;
    const punta = 16 * escala;
    ctxOverlay.strokeStyle = haciaAbajo ? "#28d17c" : "#ff5b5b";
    ctxOverlay.fillStyle = ctxOverlay.strokeStyle;
    ctxOverlay.lineWidth = 5 * escala;
    ctxOverlay.lineCap = "round";
    ctxOverlay.beginPath();
    ctxOverlay.moveTo(x, desde);
    ctxOverlay.lineTo(x, hasta);
    ctxOverlay.stroke();
    ctxOverlay.beginPath();
    ctxOverlay.moveTo(x, hasta);
    ctxOverlay.lineTo(x - punta * 0.6, hasta - punta * dir);
    ctxOverlay.lineTo(x + punta * 0.6, hasta - punta * dir);
    ctxOverlay.closePath();
    ctxOverlay.fill();
  }

  // Semáforo del codo: mismos tramos de ángulo que usaba el backend con sus
  // círculos concéntricos (cuanto más flexionado, más grande y más rojo).
  function nivelCodo(angulo) {
    if (angulo >= 160) return { color: "#28d17c", r: 10 };
    if (angulo >= 135) return { color: "#ffb400", r: 18 };
    if (angulo >= 115) return { color: "#e66b00", r: 23 };
    if (angulo >= 100) return { color: "#ff5000", r: 26 };
    if (angulo >= 85) return { color: "#ff4b00", r: 30 };
    return { color: "#ff1900", r: 34 };
  }

  function dibujarOverlay() {
    if (!ajustarCanvasOverlay()) return;
    const w = canvasOverlay.clientWidth;
    const h = canvasOverlay.clientHeight;
    ctxOverlay.clearRect(0, 0, w, h);

    const geo = geometriaVideo();
    if (!geo || !landmarksActuales) return;

    const tipo = selectorEjercicio.value;
    const info = infoActual;
    const color = colorEstado(info);
    // Todos los grosores/radios se escalan respecto de los 640px de ancho
    // con que se calibró el dibujo original en el backend.
    const escala = geo.dw / 640;
    const punto = (i) => ({
      x: geo.offX + landmarksActuales[i][0] * geo.dw,
      y: geo.offY + landmarksActuales[i][1] * geo.dh,
      v: landmarksActuales[i][2],
    });
    const visible = (i) => landmarksActuales[i] && landmarksActuales[i][2] >= VISIBILIDAD_MINIMA;

    // 1. Esqueleto completo, tenue, como referencia.
    ctxOverlay.strokeStyle = "rgba(255,255,255,.55)";
    ctxOverlay.lineWidth = Math.max(1, 2 * escala);
    ctxOverlay.lineCap = "round";
    CONEXIONES.forEach(([a, b]) => {
      if (!visible(a) || !visible(b)) return;
      const pa = punto(a);
      const pb = punto(b);
      ctxOverlay.beginPath();
      ctxOverlay.moveTo(pa.x, pa.y);
      ctxOverlay.lineTo(pb.x, pb.y);
      ctxOverlay.stroke();
    });

    // 2. Segmentos que importan para el ejercicio, gruesos y con el color
    //    del estado de la sesión (verde contando, amarillo validando postura,
    //    rojo si hay un error de forma detectado por el Aporte A).
    ctxOverlay.strokeStyle = color;
    ctxOverlay.lineWidth = Math.max(4, 11 * escala);
    (SEGMENTOS_PRINCIPALES[tipo] || []).forEach(([a, b]) => {
      if (!visible(a) || !visible(b)) return;
      const pa = punto(a);
      const pb = punto(b);
      ctxOverlay.beginPath();
      ctxOverlay.moveTo(pa.x, pa.y);
      ctxOverlay.lineTo(pb.x, pb.y);
      ctxOverlay.stroke();
    });

    // 3. Arco del ángulo principal en la articulación medida.
    (ARCOS_ANGULO[tipo] || []).forEach(([j, a, b]) => {
      if (!visible(j) || !visible(a) || !visible(b)) return;
      dibujarArcoAngulo(punto(j), punto(a), punto(b), Math.max(20, 46 * escala), color);
    });

    // 4. Articulaciones.
    const destacados = JOINTS_DESTACADOS[tipo] || [];
    landmarksActuales.forEach((lm, i) => {
      if (lm[2] < VISIBILIDAD_MINIMA) return;
      const p = punto(i);
      const esClave = destacados.includes(i);
      ctxOverlay.beginPath();
      ctxOverlay.arc(p.x, p.y, (esClave ? 7 : 3.5) * Math.max(0.7, escala), 0, 2 * Math.PI);
      ctxOverlay.fillStyle = esClave ? color : "rgba(255,255,255,.9)";
      ctxOverlay.fill();
      if (esClave) {
        ctxOverlay.strokeStyle = "rgba(0,0,0,.55)";
        ctxOverlay.lineWidth = 2 * Math.max(0.7, escala);
        ctxOverlay.stroke();
      }
    });

    // 5. Semáforo de flexión de codo (solo pushup), como en el backend.
    if (tipo === "pushup") {
      [[13, info.angulo_codo_izq], [14, info.angulo_codo_der]].forEach(([j, ang]) => {
        if (!visible(j) || typeof ang !== "number") return;
        const p = punto(j);
        const nivel = nivelCodo(ang);
        ctxOverlay.beginPath();
        ctxOverlay.arc(p.x, p.y, nivel.r * Math.max(0.6, escala), 0, 2 * Math.PI);
        ctxOverlay.fillStyle = nivel.color;
        ctxOverlay.globalAlpha = 0.55;
        ctxOverlay.fill();
        ctxOverlay.globalAlpha = 1;
      });
    }

    // 6. Flecha de dirección de la repetición.
    // FIX: antes se leía fase_up/fase_down directo del estado heredado
    // up/down, cuyo significado está invertido entre sentadilla y flexión
    // (ver _direccion_sugerida en app/functions.py) — eso hacía que la
    // flecha mostrara "sube" cuando tocaba bajar (y viceversa) en
    // sentadilla, y que no se dibujara nada durante la fase de retorno en
    // ambos ejercicios. El backend ahora manda un cue ya traducido y sin
    // ambigüedad ("bajar"/"subir"/null).
    if (info.direccion_sugerida === "bajar") {
      dibujarFlechaDireccion(geo, true, Math.max(0.6, escala));
    } else if (info.direccion_sugerida === "subir") {
      dibujarFlechaDireccion(geo, false, Math.max(0.6, escala));
    }
  }

  // Repintar por requestAnimationFrame (y no solo al llegar un frame del
  // backend) mantiene el overlay alineado al redimensionar la ventana o al
  // entrar/salir de pantalla completa, sin depender de la cadencia de red.
  function bucleOverlay() {
    if (modoOverlayActivo) dibujarOverlay();
    animacionOverlay = requestAnimationFrame(bucleOverlay);
  }

  function limpiarOverlay() {
    landmarksActuales = null;
    infoActual = {};
    if (canvasOverlay.width && canvasOverlay.height) {
      ctxOverlay.clearRect(0, 0, canvasOverlay.width, canvasOverlay.height);
    }
  }

  /* ------------------------------------------------------------------
   * GUÍA POR VOZ (requisito N1 del informe de estado: instrucciones
   * habladas). Usa la API SpeechSynthesis del navegador, sin dependencias
   * ni servicios externos. Se limita a una frase cada VOZ_PAUSA_MS para no
   * encimar mensajes ni hablar sin parar.
   * ------------------------------------------------------------------ */
  const VOZ_PAUSA_MS = 2500;
  let ultimaVozMs = 0;
  let ultimoMensajeVoz = "";

  function hablar(texto, prioritario) {
    if (!checkboxVoz || !checkboxVoz.checked) return;
    if (!("speechSynthesis" in window)) return;
    const ahora = performance.now();
    // El conteo de repeticiones es prioritario: interrumpe lo que se esté
    // diciendo, porque llegar tarde con el número lo vuelve confuso.
    if (!prioritario) {
      if (ahora - ultimaVozMs < VOZ_PAUSA_MS) return;
      if (texto === ultimoMensajeVoz) return;
    }
    ultimaVozMs = ahora;
    ultimoMensajeVoz = texto;
    if (prioritario) window.speechSynthesis.cancel();
    const frase = new SpeechSynthesisUtterance(texto);
    frase.lang = "es-ES";
    frase.rate = 1.05;
    window.speechSynthesis.speak(frase);
  }

  function detenerVoz() {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    ultimaVozMs = 0;
    ultimoMensajeVoz = "";
  }

  // Lista las cámaras disponibles (webcam integrada, Obsbot USB, etc.) en
  // el selector. Los `label` reales solo llegan si el navegador ya
  // concedió permiso de cámara antes (si no, vienen vacíos y se muestra
  // "Cámara N" como respaldo).
  async function listarCamaras() {
    let dispositivos;
    try {
      dispositivos = await navigator.mediaDevices.enumerateDevices();
    } catch (err) {
      return;
    }
    const camaras = dispositivos.filter((d) => d.kind === "videoinput");
    const valorPrevio = selectorCamara.value;
    selectorCamara.innerHTML = '<option value="">Cámara predeterminada</option>';
    camaras.forEach((cam, i) => {
      const opt = document.createElement("option");
      opt.value = cam.deviceId;
      opt.textContent = cam.label || `Cámara ${i + 1}`;
      selectorCamara.appendChild(opt);
    });
    if (camaras.some((c) => c.deviceId === valorPrevio)) {
      selectorCamara.value = valorPrevio;
    }
  }

  // Pide permiso de cámara solo para "desbloquear" los nombres reales de
  // los dispositivos (enumerateDevices() los oculta sin permiso previo) y
  // corta el stream de inmediato: no se ve nada en pantalla, solo sirve
  // para poblar el selector con nombres como "Obsbot Tiny 2" en vez de
  // "Cámara 1".
  async function detectarCamaras() {
    try {
      const permiso = await navigator.mediaDevices.getUserMedia({ video: true });
      permiso.getTracks().forEach((track) => track.stop());
    } catch (err) {
      estadoTexto.textContent = "No se pudo acceder a la cámara: " + err.message;
      return;
    }
    await listarCamaras();
  }

  async function iniciar() {
    // Guarda de reentrada: `iniciar` es asíncrona (espera el permiso de
    // cámara), así que sin esto un doble clic —o un clic mientras el
    // navegador todavía pide permiso— abriría dos streams y dos sockets,
    // dejando el primero huérfano y consumiendo la cámara.
    if (stream || socket) return;
    botonIniciar.disabled = true;

    // Estado de transporte limpio en cada arranque. Es lo que arregla el bug
    // de "detener e iniciar deja la imagen congelada": si la sesión anterior
    // se detuvo con un frame en vuelo, `enviandoFrame` quedaba en true para
    // siempre y `enviarFrame` cortaba en su primera línea en cada intento —
    // la sesión nueva no enviaba ni un frame y la pantalla se quedaba con la
    // última imagen de la sesión anterior.
    enviandoFrame = false;
    cicloInicioMs = 0;
    ultimoEnvioTs = 0;
    marcasTiempoFrames = [];
    ultimoCount = 0;
    limpiarOverlay();

    // El modo se fija al arrancar (no se puede conmutar en caliente porque
    // cambia lo que el backend devuelve por frame): con overlay se muestra el
    // <video> local y se dibuja encima; sin overlay se muestra el <img> con
    // el frame anotado que manda el servidor.
    modoOverlayActivo = !checkboxOverlay || checkboxOverlay.checked;
    video.hidden = !modoOverlayActivo;
    canvasOverlay.hidden = !modoOverlayActivo;
    imagenSalida.hidden = modoOverlayActivo;

    // OPTIMIZACIÓN DE FLUIDEZ: valores "ideal" (no "exact"/"max") para que
    // cualquier cámara (webcam integrada, Obsbot, etc.) pueda elegir el modo
    // soportado más cercano sin fallar si no tiene exactamente 640x480. Se
    // pide explícitamente frameRate porque, sin pedirlo, algunas cámaras
    // (sobre todo las USB con varios modos, como la Obsbot) eligen su modo
    // de mayor resolución por defecto, que suele venir con menos fps — el
    // backend igual reduce el frame si la cámara entrega algo más grande
    // (ver `_ANCHO_MAX_PROCESAMIENTO` en app/socket_events.py), así que acá
    // solo hace falta guiar la elección, no forzarla.
    const videoConstraints = {
      width: { ideal: 640 },
      height: { ideal: 480 },
      frameRate: { ideal: 30 },
    };
    if (selectorCamara.value) {
      videoConstraints.deviceId = { exact: selectorCamara.value };
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: videoConstraints });
    } catch (err) {
      estadoTexto.textContent = "No se pudo acceder a la cámara: " + err.message;
      stream = null;
      botonIniciar.disabled = false; // se deshabilitó arriba por la guarda de reentrada
      return;
    }

    // Si la cámara elegida se desconecta en caliente (p. ej. desenchufar la
    // Obsbot en plena sesión), el track muere y los frames que se sigan
    // enviando quedan congelados en la última imagen sin ninguna explicación
    // en pantalla. Se corta la sesión de forma ordenada y se avisa.
    stream.getVideoTracks().forEach((track) => {
      track.addEventListener("ended", () => {
        detener();
        estadoTexto.textContent = "La cámara se desconectó. Vuelve a elegirla y presiona Iniciar.";
        listarCamaras();
      });
    });
    // Ahora que hay permiso concedido, refresca el selector con los
    // nombres reales por si el usuario no alcanzó a apretar "Detectar
    // cámaras" antes de iniciar.
    listarCamaras();
    video.srcObject = stream;
    await video.play();

    canvasEntrada.width = video.videoWidth || 640;
    canvasEntrada.height = video.videoHeight || 480;

    // DIAGNÓSTICO: lo que la cámara realmente entregó al navegador (no
    // necesariamente lo pedido con "ideal" — cada cámara/driver decide qué
    // modo soportado usar). Si acá ya aparece un frameRate bajo (p. ej.
    // <20), el techo está en la cámara/driver, no en el resto del pipeline.
    marcasTiempoFrames = [];
    const config = stream.getVideoTracks()[0]?.getSettings?.() || {};
    const fpsNominal = config.frameRate ? Math.round(config.frameRate) : "?";
    if (diagnosticoCamaraTexto) {
      diagnosticoCamaraTexto.textContent =
        `Cámara: ${config.width ?? "?"}x${config.height ?? "?"} @ ${fpsNominal} fps (nominal) — midiendo fps real...`;
    }

    // `forceNew: true` es obligatorio acá: sin él, Socket.IO cachea el
    // Manager por URL y `io()` devuelve **el mismo objeto Socket** en cada
    // Iniciar, de modo que los `socket.on(...)` de abajo se apilaban sobre
    // los de las sesiones anteriores (tras 3 ciclos Detener/Iniciar, cada
    // `frame_procesado` se procesaba 3 veces, se creaban 3 blob URLs por
    // frame y se emitía `iniciar_sesion` 3 veces al conectar).
    medicion = [];
    window.__medicion = medicion;
    socket = io({ forceNew: true });
    socket.on("connect", () => {
      // Se re-emite en cada reconexión (Socket.IO reconecta solo ante un
      // corte de red breve, común en wifi doméstico): el backend crea una
      // EjercicioSession nueva y el contador de repeticiones se reinicia.
      // Se avisa explícitamente para que no parezca un conteo perdido sin
      // motivo (ver "reconnect" más abajo para el caso de corte real).
      estadoTexto.textContent = "Conectado. Iniciando sesión de ejercicio...";
      socket.emit("iniciar_sesion", {
        token: tokenEvaluacion || undefined,
        tipo_ejercicio: selectorEjercicio.value,
        usar_filtro: checkboxFiltro.checked,
        modo_overlay: modoOverlayActivo,
      });
    });
    socket.on("sesion_lista", () => {
      estadoTexto.textContent = "Evaluando...";
      // "sesion_lista" puede llegar más de una vez (p. ej. tras una
      // reconexión automática de Socket.IO); programarSiguienteFrame ya
      // limpia cualquier envío pendiente antes de agendar uno nuevo, así que
      // no queda más de una cadena de envíos corriendo en paralelo.
      programarSiguienteFrame(0);
    });
    socket.on("error_sesion", (data) => {
      estadoTexto.textContent = "Error: " + data.mensaje;
    });
    // FIX: error de un frame puntual (backend lo captura y descarta, ver
    // app/socket_events.py) — a diferencia de "error_sesion" (sesión
    // inválida, no hay nada que reintentar), acá sí hay que reanudar el
    // envío o la sesión queda congelada para siempre: `enviandoFrame` solo
    // se resetea al recibir "frame_procesado", que en este caso nunca
    // llega.
    socket.on("error_frame", (data) => {
      estadoTexto.textContent = "Aviso: " + data.mensaje;
      enviandoFrame = false;
      const transcurrido = performance.now() - ultimoEnvioTs;
      programarSiguienteFrame(Math.max(0, INTERVALO_MINIMO_MS - transcurrido));
    });
    socket.on("frame_procesado", (data) => {
      enviandoFrame = false;
      if (modoOverlayActivo) {
        // Modo overlay: solo llegan coordenadas; el video que se ve es el
        // <video> local, que no depende del backend para avanzar.
        landmarksActuales = data.landmarks || null;
        infoActual = data;
      } else if (data.image) {
        // Modo comparación (overlay desactivado): llega el frame ya anotado
        // como binario. Se arma un blob URL para el <img> y se libera el
        // anterior — si no se revoca, cada frame deja una URL de objeto viva
        // en memoria para siempre (fuga progresiva en una sesión larga).
        const blob = data.image instanceof Blob
          ? data.image
          : new Blob([data.image], { type: "image/jpeg" });
        const urlAnterior = imagenSalida.src;
        imagenSalida.src = URL.createObjectURL(blob);
        if (urlAnterior && urlAnterior.startsWith("blob:")) {
          URL.revokeObjectURL(urlAnterior);
        }
      }
      actualizarPanel(data);
      actualizarAlertas(data);

      // DIAGNÓSTICO: fps real de punta a punta (captura + red + backend),
      // medido por la cadencia real de respuestas recibidas, más el
      // desglose de a qué tramo pertenece el tiempo: captura/codificación
      // en el navegador (dibujar el canvas + toDataURL, un trabajo síncrono
      // que compite por CPU con el resto de la página), tiempo real dentro
      // del backend (que el propio servidor reporta en `tiempo_backend_ms`,
      // ver app/socket_events.py) y lo que sobra (red + overhead de
      // socket.io + el propio `setTimeout`).
      const ahoraLlegada = performance.now();
      marcasTiempoFrames.push(ahoraLlegada);
      if (medirCaudal) {
        const { image, ...resto } = data;
        medicion.push({
          t_ms: Math.round(ahoraLlegada),
          bytes_subida: medicionBytesEnvio,
          bytes_bajada: (image ? image.size ?? image.byteLength ?? 0 : 0) + JSON.stringify(resto).length,
          captura_ms: Math.round((ultimoEnvioTs - cicloInicioMs) * 10) / 10,
          ciclo_ms: Math.round((ahoraLlegada - cicloInicioMs) * 10) / 10,
          backend_ms: data.tiempo_backend_ms ?? null,
          camara: stream?.getVideoTracks()[0]?.getSettings?.()
            ? `${canvasEntrada.width}x${canvasEntrada.height}` : null,
        });
      }
      if (diagnosticoCamaraTexto) {
        const fps = fpsMedido();
        const config = stream?.getVideoTracks()[0]?.getSettings?.() || {};
        const fpsNominal = config.frameRate ? Math.round(config.frameRate) : "?";
        let texto = `Cámara: ${config.width ?? "?"}x${config.height ?? "?"} @ ${fpsNominal} fps (nominal) — `;
        texto += fps !== null ? `${fps.toFixed(1)} fps reales` : "midiendo fps real...";
        if (typeof data.tiempo_backend_ms === "number" && cicloInicioMs) {
          const captura = ultimoEnvioTs - cicloInicioMs;
          const total = ahoraLlegada - cicloInicioMs;
          const otros = Math.max(0, total - captura - data.tiempo_backend_ms);
          texto += ` (captura navegador ${captura.toFixed(0)}ms · backend ${data.tiempo_backend_ms.toFixed(0)}ms · red/otros ${otros.toFixed(0)}ms)`;
        }
        diagnosticoCamaraTexto.textContent = texto;
      }

      // Encadena el siguiente envío apenas se recibe la respuesta del
      // anterior, respetando solo un piso mínimo (INTERVALO_MINIMO_MS) para
      // no saturar; ver comentario de FPS_MAX_ENVIO más arriba.
      const transcurrido = performance.now() - ultimoEnvioTs;
      programarSiguienteFrame(Math.max(0, INTERVALO_MINIMO_MS - transcurrido));
    });
    socket.on("disconnect", () => {
      if (temporizadorSiguienteFrame) clearTimeout(temporizadorSiguienteFrame);
      estadoTexto.textContent = "Desconectado";
    });
    socket.on("reconnect_attempt", () => {
      estadoTexto.textContent = "Conexión perdida, reconectando...";
    });

    // El bucle de repintado del overlay corre mientras dure la sesión: así
    // el esqueleto se mantiene alineado al redimensionar la ventana o entrar
    // a pantalla completa, sin depender de que llegue un frame del backend.
    if (animacionOverlay === null) bucleOverlay();

    botonIniciar.disabled = true;
    botonDetener.disabled = false;
    selectorEjercicio.disabled = true;
    selectorCamara.disabled = true;
    botonActualizarCamaras.disabled = true;
    if (checkboxOverlay) checkboxOverlay.disabled = true;
  }

  // Semáforo del estado de la máquina L5/L6, para leer de un vistazo si el
  // sistema está contando o esperando algo del paciente.
  //
  // FIX: el orden anterior cortaba en `!data.detectado` ANTES de mirar
  // `estado_sesion`, y "persona_perdida" (los ~15 frames de gracia de L5)
  // siempre viaja con `detectado: false` — la rama "persona_perdida" =
  // amarillo nunca se ejecutaba, el semáforo quedaba rojo sólido igual que
  // "nunca se detectó a nadie", perdiendo la distinción que L5 existe para
  // dar (conteo preservado, solo esperando que la persona vuelva a cuadro).
  function claseSemaforo(data) {
    switch (data.estado_sesion) {
      case "contando": return "verde";
      case "validando_postura":
      case "persona_perdida": return "amarillo";
      case "sin_persona": return "rojo";
      default: return data.detectado ? "verde" : "rojo"; // modo debug (sin estado_sesion)
    }
  }

  // MEJORA VISUAL: marcador de repeticiones con realce al sumar, semáforo de
  // estado, barra del ángulo y guía por voz. Todo se alimenta de los campos
  // que ya viajaban en el `info` dict del backend.
  function actualizarPanel(data) {
    const count = typeof data.count === "number" ? data.count : 0;
    contadorTexto.textContent = count;
    if (count > ultimoCount) {
      // Refuerzo positivo al completar una repetición: pulso del marcador,
      // destello verde y el número dicho en voz alta.
      marcador.classList.remove("pulso");
      void marcador.offsetWidth; // fuerza reflow para poder repetir la animación
      marcador.classList.add("pulso");
      flashRep.classList.remove("on");
      void flashRep.offsetWidth;
      flashRep.classList.add("on");
      hablar(String(count), true);
    }
    ultimoCount = count;

    const angulo = data.angulo_cadera ?? data.angulo_codo ?? data.angulo_rodilla;
    if (data.detectado && typeof angulo === "number") {
      anguloTexto.textContent = angulo;
      gaugeAngulo.style.width = Math.max(0, Math.min(100, (angulo / 180) * 100)) + "%";
    } else {
      anguloTexto.textContent = "-";
      gaugeAngulo.style.width = "0%";
    }

    // `mensaje` lo arma el backend según el estado de la sesión (L5/L6:
    // "Colócate en la posición inicial...", "Más de una persona...", etc.).
    // Solo se reescribe cuando cambia: el texto está en una región aria-live y
    // reescribirlo en cada frame haría que el lector de pantalla lo repita.
    const textoEstado = data.detectado
      ? (data.mensaje || "Persona detectada")
      : (data.mensaje || "No se detecta a la persona en cámara");
    if (estadoTexto.textContent !== textoEstado) estadoTexto.textContent = textoEstado;
    semaforoEstado.className = "semaforo " + claseSemaforo(data);

    // Voz: los errores de forma (seguridad del adulto mayor) tienen
    // prioridad sobre el mensaje de estado de la sesión.
    const errorActivo = (data.errores_forma || []).find((e) => e.alerta);
    if (errorActivo) {
      hablar(errorActivo.mensaje, false);
    } else if (!data.detectado && data.mensaje) {
      hablar(data.mensaje, false);
    }
  }

  // MEJORA VISUAL: arma el panel de alertas (badges de Bootstrap) a partir
  // de los campos que ya vienen en cada `frame_procesado` — reemplaza el
  // texto que antes se quemaba con cv.putText sobre la imagen (asimetría,
  // movimiento brusco, repetición incompleta, errores de forma del
  // Aporte A, aviso de múltiples personas de L5).
  function actualizarAlertas(data) {
    const badges = [];
    if (data.alerta_asimetria) {
      const valor = data.asimetria_cadera ?? data.asimetria_codo;
      badges.push(["bg-danger", `Asimetría: ${valor}°`]);
    }
    if (data.movimiento_brusco) {
      badges.push(["bg-warning text-dark", "Movimiento brusco"]);
    }
    if (data.repeticion_incompleta) {
      badges.push(["bg-warning text-dark", "Última repetición incompleta"]);
    }
    (data.errores_forma || []).forEach((e) => {
      if (e.alerta) badges.push(["bg-danger", e.mensaje]);
    });
    if (data.multiples_personas) {
      badges.push(["bg-info text-dark", "Más de una persona; se evalúa a la más cercana"]);
    }

    // Igual que el estado: región aria-live, se reescribe solo si cambió.
    const html = badges
      .map(([clase, texto]) => `<span class="badge ${clase} fs-6 p-2">${texto}</span>`)
      .join("");
    if (alertasContenedor.innerHTML !== html) alertasContenedor.innerHTML = html;
  }

  checkboxFiltro.addEventListener("change", () => {
    if (socket && socket.connected) {
      socket.emit("toggle_filtro", { activo: checkboxFiltro.checked });
    }
  });

  function programarSiguienteFrame(delayMs) {
    if (temporizadorSiguienteFrame) clearTimeout(temporizadorSiguienteFrame);
    temporizadorSiguienteFrame = setTimeout(enviarFrame, delayMs);
  }

  function enviarFrame() {
    if (enviandoFrame || !socket || !socket.connected) return;
    cicloInicioMs = performance.now();
    ctx.drawImage(video, 0, 0, canvasEntrada.width, canvasEntrada.height);
    enviandoFrame = true;
    // OPTIMIZACIÓN DE FLUIDEZ: `toBlob` (asíncrono, no bloquea el hilo
    // principal del navegador mientras comprime a JPEG) reemplaza a
    // `toDataURL` (síncrono) — y el Blob binario resultante se manda tal
    // cual por el socket en vez de convertirlo antes a texto base64 (ver
    // comentario de arriba y app/socket_events.py). `enviandoFrame` ya
    // quedó en `true` antes de este callback para no reencolar un envío
    // mientras el anterior todavía se está codificando.
    canvasEntrada.toBlob(
      (blob) => {
        if (!blob || !socket || !socket.connected) {
          enviandoFrame = false;
          return;
        }
        ultimoEnvioTs = performance.now();
        medicionBytesEnvio = blob.size;
        socket.emit("frame", blob);
      },
      "image/jpeg",
      0.7
    );
  }

  // Cierra la sesión: si está ligada a una rutina, antes pide al servidor que guarde el
  // resultado y espera su acuse (máx. 2 s; si no llega, la desconexión lo guarda igual).
  function detener() {
    if (socket && tokenEvaluacion && socket.connected) {
      const conexion = socket;
      if (temporizadorSiguienteFrame) {
        clearTimeout(temporizadorSiguienteFrame);
        temporizadorSiguienteFrame = null;
      }
      socket = null;
      conexion.timeout(2000).emit("finalizar_sesion", (error, respuesta) => {
        conexion.off();
        conexion.disconnect();
        cerrarLocal();
        if (!error && respuesta && respuesta.mensaje) estadoTexto.textContent = respuesta.mensaje;
      });
      return;
    }
    cerrarLocal();
  }

  function cerrarLocal() {
    descargarMedicion();
    if (temporizadorSiguienteFrame) {
      clearTimeout(temporizadorSiguienteFrame);
      temporizadorSiguienteFrame = null;
    }
    if (socket) {
      // `off()` antes de desconectar: si no, los handlers de la sesión que se
      // está cerrando siguen vivos y el "disconnect" que dispara la propia
      // desconexión pisa el texto de estado con "Desconectado" justo después
      // de escribir "Detenido".
      socket.off();
      socket.disconnect();
      socket = null;
    }
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      // Anular la referencia es parte del arreglo: la guarda de reentrada de
      // `iniciar()` mira `stream`, y un stream muerto pero no anulado
      // impediría volver a arrancar.
      stream = null;
    }
    video.srcObject = null;
    // Un frame que quedó en vuelo al detener dejaba esta bandera en true para
    // siempre, y la sesión siguiente no llegaba a enviar nada (ver comentario
    // en `iniciar`).
    enviandoFrame = false;
    cicloInicioMs = 0;
    // Además de liberar el blob, se quita la imagen: si solo se revocaba la
    // URL, el último frame de la sesión anterior seguía visible y parecía que
    // la cámara seguía "pegada" en esa imagen.
    if (imagenSalida.src && imagenSalida.src.startsWith("blob:")) {
      URL.revokeObjectURL(imagenSalida.src);
    }
    imagenSalida.removeAttribute("src");
    // Se corta el bucle de repintado y se limpia el esqueleto: si no, quedaría
    // dibujado el último esqueleto recibido sobre un video ya apagado.
    if (animacionOverlay !== null) {
      cancelAnimationFrame(animacionOverlay);
      animacionOverlay = null;
    }
    limpiarOverlay();
    detenerVoz();
    ultimoCount = 0;
    botonIniciar.disabled = false;
    botonDetener.disabled = true;
    selectorEjercicio.disabled = tipoFijo;  // en una rutina el ejercicio nunca se puede cambiar
    selectorCamara.disabled = false;
    botonActualizarCamaras.disabled = false;
    if (checkboxOverlay) checkboxOverlay.disabled = false;
    estadoTexto.textContent = "Detenido";
    semaforoEstado.className = "semaforo gris";
    gaugeAngulo.style.width = "0%";
    anguloTexto.textContent = "-";
    alertasContenedor.innerHTML = "";
    if (diagnosticoCamaraTexto) diagnosticoCamaraTexto.textContent = "";
    marcasTiempoFrames = [];
  }

  botonIniciar.addEventListener("click", iniciar);
  botonDetener.addEventListener("click", detener);
  botonActualizarCamaras.addEventListener("click", detectarCamaras);

  // Modo paciente: el escenario completo (video + esqueleto + marcador) a
  // pantalla completa, con las tipografías agrandadas por CSS para que el
  // adulto mayor pueda leer el contador y las indicaciones desde lejos.
  if (botonPantallaCompleta) {
    botonPantallaCompleta.addEventListener("click", () => {
      if (document.fullscreenElement) {
        document.exitFullscreen();
      } else if (escenarioVideo.requestFullscreen) {
        escenarioVideo.requestFullscreen().catch(() => {
          estadoTexto.textContent = "El navegador no permitió pantalla completa.";
        });
      }
    });
  }

  // Al apagar la voz en medio de una frase hay que cortar lo que se esté
  // diciendo; si no, el navegador termina de leerla igual.
  if (checkboxVoz) {
    checkboxVoz.addEventListener("change", () => {
      if (!checkboxVoz.checked) detenerVoz();
    });
  }
  // Refresca la lista si se conecta/desconecta una cámara (p. ej. enchufar
  // la Obsbot) mientras la página ya está abierta.
  if (navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener("devicechange", listarCamaras);
  }
  // Al cerrar la pestaña no se pide el acuse (la página se va antes de que llegue): se corta la
  // conexión y el servidor guarda lo realizado como «desconexion», siempre igual.
  window.addEventListener("beforeunload", cerrarLocal);
  listarCamaras();
})();
