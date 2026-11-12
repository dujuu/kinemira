/*
 * Dibujo del esqueleto sobre el video, en el navegador (overlay). Es el código de dibujo que estaba en
 * la antigua app/static/js/camara.js, movido tal cual a un módulo para que la pantalla de evaluación (Vue) lo use sin mezclarlo con
 * el estado de la pantalla. Solo toca el canvas: no sabe de botones, textos ni de la conexión.
 */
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
  // Los 15 agregados el 12/11/2026 (misma tabla que perfil.segmentos() en app/vision_perfiles.py).
  head_turn: [0, 7, 8, 11, 12],
  neck_retraction: [7, 8, 11, 12, 23, 24],
  back_extension: [11, 12, 23, 24, 25, 26],
  trunk_rotation: [11, 12, 23, 24],
  tandem_stand: [23, 24, 25, 26, 27, 28],
  one_leg_stand: [23, 24, 25, 26, 27, 28],
  side_walk: [23, 24, 25, 26, 27, 28],
  walk_backward: [23, 24, 25, 26, 27, 28],
  tandem_walk: [23, 24, 25, 26, 27, 28],
  tandem_walk_backward: [23, 24, 25, 26, 27, 28],
  heel_walk: [23, 24, 25, 26, 27, 28],
  toe_walk: [23, 24, 25, 26, 27, 28],
  figure_eight: [0, 7, 8, 11, 12, 23, 24],
  stair_step: [23, 24, 25, 26, 27, 28],
  walking_plan: [23, 24, 25, 26, 27, 28],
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
  head_turn: [[11, 12], [7, 0], [8, 0]],
  neck_retraction: [[7, 11], [8, 12], [11, 23], [12, 24]],
  back_extension: [[11, 23], [12, 24], [23, 25], [24, 26]],
  trunk_rotation: [[11, 12], [11, 23], [12, 24], [23, 24]],
  tandem_stand: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  one_leg_stand: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  side_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  walk_backward: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  tandem_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  tandem_walk_backward: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  heel_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  toe_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  figure_eight: [[11, 12], [11, 23], [12, 24], [23, 24], [7, 0], [8, 0]],
  stair_step: [[23, 25], [25, 27], [24, 26], [26, 28]],
  walking_plan: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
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
  stair_step: [[25, 23, 27], [26, 24, 28]],
  // Los demás agregados el 12/11/2026 miden desvíos, separaciones o tiempos, no un ángulo entre dos segmentos: sin arco.
  // heel_raise, toe_raise y hip_abduction miden una inclinación respecto del suelo o la vertical, no un ángulo entre dos segmentos: sin arco.
  dibujar_articulaciones: [],
};

const VISIBILIDAD_MINIMA = 0.5; // igual criterio que el backend

export function crearOverlay({ video, canvasOverlay, obtenerTipo }) {
  const ctxOverlay = canvasOverlay.getContext("2d");
  let landmarksActuales = null;
  let infoActual = {};
  let animacionOverlay = null;
  let activo = true;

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

    const tipo = obtenerTipo();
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
    if (activo) dibujarOverlay();
    animacionOverlay = requestAnimationFrame(bucleOverlay);
  }

  function limpiarOverlay() {
    landmarksActuales = null;
    infoActual = {};
    if (canvasOverlay.width && canvasOverlay.height) {
      ctxOverlay.clearRect(0, 0, canvasOverlay.width, canvasOverlay.height);
    }
  }

  return {
    /** Deja los datos del último cuadro; el bucle los dibuja. */
    actualizar(landmarks, info) { landmarksActuales = landmarks || null; infoActual = info || {}; },
    limpiar: limpiarOverlay,
    fijarActivo(valor) { activo = Boolean(valor); },
    iniciarBucle() { if (animacionOverlay === null) bucleOverlay(); },
    detenerBucle() {
      if (animacionOverlay !== null) {
        cancelAnimationFrame(animacionOverlay);
        animacionOverlay = null;
      }
    },
  };
}
