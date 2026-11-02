/*
 * Captura de cámara en el navegador para la retroalimentación en tiempo
 * real de Kinemira.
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

  // El transporte (cámara, WebSocket y bucle de envío de cuadros) vive en nucleo/transporte.js y lo comparte
  // con la pantalla de la persona mayor; este archivo solo dibuja y muestra lo que el transporte avisa.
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
    // Ejercicios de Otago con perfil (app/vision_perfiles.py): los puntos que mide cada uno, en los dos lados.
    ankle_pump: [25, 26, 27, 28, 31, 32],
    knee_flexion: [23, 24, 25, 26, 27, 28],
    heel_raise: [27, 28, 29, 30, 31, 32],
    toe_raise: [27, 28, 29, 30, 31, 32],
    knee_bend: [23, 24, 25, 26, 27, 28],
    hip_abduction: [23, 24, 27, 28],
    dibujar_articulaciones: [],
  };
  // Segmentos gruesos por ejercicio (los que el backend pintaba con grosor 20).
  const SEGMENTOS_PRINCIPALES = {
    squat: [[23, 25], [24, 26], [11, 23], [12, 24]],
    pushup: [[11, 13], [13, 15], [12, 14], [14, 16]],
    sit_to_stand: [[23, 25], [24, 26], [11, 23], [12, 24]],
    knee_extension: [[23, 25], [24, 26], [25, 27], [26, 28]],
    ankle_pump: [[25, 27], [26, 28], [27, 31], [28, 32]],
    knee_flexion: [[23, 25], [24, 26], [25, 27], [26, 28]],
    heel_raise: [[27, 29], [28, 30], [29, 31], [30, 32]],
    toe_raise: [[27, 29], [28, 30], [29, 31], [30, 32]],
    knee_bend: [[23, 25], [24, 26], [25, 27], [26, 28]],
    hip_abduction: [[23, 27], [24, 28]],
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
    ankle_pump: [[27, 25, 31], [28, 26, 32]],
    knee_flexion: [[25, 23, 27], [26, 24, 28]],
    knee_bend: [[25, 23, 27], [26, 24, 28]],
    // heel_raise, toe_raise y hip_abduction miden una inclinación respecto del suelo o la vertical, no un ángulo entre dos segmentos: sin arco.
    dibujar_articulaciones: [],
  };

  const VISIBILIDAD_MINIMA = 0.5; // igual criterio que el backend

  let landmarksActuales = null;
  let infoActual = {};
  let animacionOverlay = null;
  let modoOverlayActivo = true;
  let ultimoCount = 0; // para detectar cuándo se completa una repetición

  let deteniendo = false; // evita pedir el acuse dos veces con un doble clic en Detener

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
   * GUÍA POR VOZ (HU-18 a HU-22). Comparte los módulos de la persona mayor: nucleo/voz.js (cola con prioridad que no encima
   * ni acumula mensajes), guia/interprete.js (qué vale la pena decir) y guia/guia.js. Aquí solo se conectan al panel del
   * profesional, cuyas alertas ya se ven en las insignias. La preferencia se recuerda en este navegador (el box).
   * ------------------------------------------------------------------ */
  const CLAVE_VOZ = "kinemira.guia_por_voz";
  const voz = new Kinemira.Voz({ activa: false });
  const guia = new Kinemira.Guia({
    frases: JSON.parse((checkboxVoz && checkboxVoz.dataset.frases) || "{}"), voz,
    vista: { mostrarCorreccion() {}, mostrarRefuerzo() {} },
  });
  let ultimoAvisoEstado = "";

  try {
    if (checkboxVoz && localStorage.getItem(CLAVE_VOZ) === "1") checkboxVoz.checked = true;
  } catch (e) { /* sin almacenamiento: la voz queda apagada, como antes */ }
  voz.activar(Boolean(checkboxVoz && checkboxVoz.checked));

  function detenerVoz() {
    guia.alCerrar();
    ultimoAvisoEstado = "";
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
    // Guarda de reentrada: `iniciar` es asíncrona (espera el permiso de cámara), así que sin esto un doble clic
    // —o un clic mientras el navegador todavía pide permiso— abriría dos streams y dos sockets.
    if (transporte.stream || transporte.socket) return;
    botonIniciar.disabled = true;
    deteniendo = false;

    // Estado limpio en cada arranque (arregla «detener e iniciar deja la imagen congelada»: el transporte
    // reinicia su propio estado en cerrarConexion).
    marcasTiempoFrames = [];
    ultimoCount = 0;
    guia.reiniciar();
    voz.desbloquear();      // este clic de «Iniciar» es el gesto que el navegador exige para poder hablar
    limpiarOverlay();

    // El modo se fija al arrancar (no se puede conmutar en caliente porque cambia lo que el backend devuelve
    // por frame): con overlay se muestra el <video> local y se dibuja encima; sin overlay se muestra el <img>
    // con el frame anotado que manda el servidor.
    modoOverlayActivo = !checkboxOverlay || checkboxOverlay.checked;
    video.hidden = !modoOverlayActivo;
    canvasOverlay.hidden = !modoOverlayActivo;
    imagenSalida.hidden = modoOverlayActivo;

    let ajustes;
    try {
      ajustes = await transporte.abrirCamara({ deviceId: selectorCamara.value || undefined });
    } catch (err) {
      estadoTexto.textContent = "No se pudo acceder a la cámara: " + err.message;
      botonIniciar.disabled = false; // se deshabilitó arriba por la guarda de reentrada
      return;
    }
    // Ahora que hay permiso concedido, refresca el selector con los nombres reales por si el usuario no
    // alcanzó a apretar «Detectar cámaras» antes de iniciar.
    listarCamaras();

    // DIAGNÓSTICO: lo que la cámara realmente entregó (no necesariamente lo pedido con «ideal»). Si acá ya
    // aparece un frameRate bajo (p. ej. <20), el techo está en la cámara/driver, no en el resto del pipeline.
    marcasTiempoFrames = [];
    const fpsNominal = ajustes.frameRate ? Math.round(ajustes.frameRate) : "?";
    if (diagnosticoCamaraTexto) {
      diagnosticoCamaraTexto.textContent =
        `Cámara: ${ajustes.width ?? "?"}x${ajustes.height ?? "?"} @ ${fpsNominal} fps (nominal) — midiendo fps real...`;
    }

    medicion = [];
    window.__medicion = medicion;
    transporte.conectar();

    // El bucle de repintado del overlay corre mientras dure la sesión: así el esqueleto se mantiene alineado al
    // redimensionar la ventana o entrar a pantalla completa, sin depender de que llegue un frame del backend.
    if (animacionOverlay === null) bucleOverlay();

    botonIniciar.disabled = true;
    botonDetener.disabled = false;
    selectorEjercicio.disabled = true;
    selectorCamara.disabled = true;
    botonActualizarCamaras.disabled = true;
    if (checkboxOverlay) checkboxOverlay.disabled = true;
  }

  // Lo que el transporte avisa, traducido a lo que muestra esta pantalla.
  function alRecibirCuadro(data, meta) {
    if (modoOverlayActivo) {
      // Modo overlay: solo llegan coordenadas; el video que se ve es el <video> local, que no depende del
      // backend para avanzar.
      landmarksActuales = data.landmarks || null;
      infoActual = data;
    } else if (data.image) {
      // Modo comparación (overlay desactivado): llega el frame ya anotado como binario. Se arma un blob URL
      // para el <img> y se libera el anterior — si no se revoca, cada frame deja una URL de objeto viva en
      // memoria para siempre (fuga progresiva en una sesión larga).
      const blob = data.image instanceof Blob ? data.image : new Blob([data.image], { type: "image/jpeg" });
      const urlAnterior = imagenSalida.src;
      imagenSalida.src = URL.createObjectURL(blob);
      if (urlAnterior && urlAnterior.startsWith("blob:")) URL.revokeObjectURL(urlAnterior);
    }
    actualizarPanel(data);
    actualizarAlertas(data);

    // DIAGNÓSTICO: fps real de punta a punta (captura + red + backend), medido por la cadencia de respuestas, y
    // el desglose de a qué tramo pertenece el tiempo (captura en el navegador, backend y lo que sobra: red,
    // Socket.IO y el propio temporizador).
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
    if (diagnosticoCamaraTexto) {
      const fps = fpsMedido();
      const config = transporte.ajustesCamara();
      const fpsNominal = config.frameRate ? Math.round(config.frameRate) : "?";
      let texto = `Cámara: ${config.width ?? "?"}x${config.height ?? "?"} @ ${fpsNominal} fps (nominal) — `;
      texto += fps !== null ? `${fps.toFixed(1)} fps reales` : "midiendo fps real...";
      if (typeof data.tiempo_backend_ms === "number" && meta.inicioCicloMs) {
        const otros = Math.max(0, meta.cicloMs - meta.capturaMs - data.tiempo_backend_ms);
        texto += ` (captura navegador ${meta.capturaMs.toFixed(0)}ms · backend ${data.tiempo_backend_ms.toFixed(0)}ms · red/otros ${otros.toFixed(0)}ms)`;
      }
      diagnosticoCamaraTexto.textContent = texto;
    }
  }

  const transporte = new Kinemira.Transporte({
    video,
    canvas: canvasEntrada,
    payloadIniciar: () => ({
      token: tokenEvaluacion || undefined,
      tipo_ejercicio: selectorEjercicio.value,
      usar_filtro: checkboxFiltro.checked,
      modo_overlay: modoOverlayActivo,
    }),
    hooks: {
      onCamaraPerdida() {
        // Se corta la sesión de forma ordenada y se avisa (si no, los cuadros quedarían congelados).
        detener().then(() => {
          estadoTexto.textContent = "La cámara se desconectó. Vuelve a elegirla y presiona Iniciar.";
          listarCamaras();
        });
      },
      onConectado() {
        estadoTexto.textContent = "Conectado. Iniciando sesión de ejercicio...";
      },
      onSesionLista() {
        estadoTexto.textContent = "Evaluando...";
      },
      onErrorSesion(data) {
        estadoTexto.textContent = "Error: " + data.mensaje;
      },
      onErrorFrame(data) {
        estadoTexto.textContent = "Aviso: " + data.mensaje;
      },
      onFrame: alRecibirCuadro,
      onDesconexion() {
        estadoTexto.textContent = "Desconectado";
      },
      onReconectando() {
        estadoTexto.textContent = "Conexión perdida, reconectando...";
      },
    },
  });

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
      // destello verde (el número lo dice la guía).
      marcador.classList.remove("pulso");
      void marcador.offsetWidth; // fuerza reflow para poder repetir la animación
      marcador.classList.add("pulso");
      flashRep.classList.remove("on");
      void flashRep.offsetWidth;
      flashRep.classList.add("on");
    }
    ultimoCount = count;
    guia.alCuadro(data);

    const angulo = data.angulo_cadera ?? data.angulo_codo ?? data.angulo_rodilla ?? data.angulo_principal;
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

    // Sin persona en cuadro la guía no interpreta nada: el aviso de estado se dice una vez por cambio.
    if (!data.detectado && data.mensaje && data.mensaje !== ultimoAvisoEstado) {
      ultimoAvisoEstado = data.mensaje;
      voz.decir(data.mensaje, { clase: "CORRECCION" });
    } else if (data.detectado) {
      ultimoAvisoEstado = "";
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
    transporte.emitir("toggle_filtro", { activo: checkboxFiltro.checked });
  });

  // Cierra la sesión: si está ligada a una rutina, antes pide al servidor que guarde el resultado y espera su
  // acuse (máx. 2 s; si no llega, la desconexión lo guarda igual).
  async function detener() {
    if (deteniendo) return;
    if (tokenEvaluacion && transporte.conectado) {
      deteniendo = true;
      const { error, respuesta } = await transporte.finalizarSesion();
      cerrarLocal();
      if (!error && respuesta && respuesta.mensaje) estadoTexto.textContent = respuesta.mensaje;
      return;
    }
    cerrarLocal();
  }

  function cerrarLocal() {
    descargarMedicion();
    // Conexión y cámara; el transporte deja limpio todo su estado de envío (un cuadro en vuelo al detener
    // dejaba la bandera en «enviando» para siempre y la sesión siguiente no enviaba nada).
    transporte.cerrarTodo();
    // Además de liberar el blob, se quita la imagen: si solo se revocaba la URL, el último frame de la sesión
    // anterior seguía visible y parecía que la cámara seguía «pegada» en esa imagen.
    if (imagenSalida.src && imagenSalida.src.startsWith("blob:")) {
      URL.revokeObjectURL(imagenSalida.src);
    }
    imagenSalida.removeAttribute("src");
    // Se corta el bucle de repintado y se limpia el esqueleto: si no, quedaría dibujado el último esqueleto
    // recibido sobre un video ya apagado.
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
      voz.activar(checkboxVoz.checked);       // en vivo: no reinicia la sesión ni pierde el contador
      try { localStorage.setItem(CLAVE_VOZ, checkboxVoz.checked ? "1" : "0"); } catch (e) { /* no se recuerda */ }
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
