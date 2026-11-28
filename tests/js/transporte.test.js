// Pruebas del transporte de la cámara (app/static/js/nucleo/transporte.js) con un socket, un canvas y un video falsos.
// Se ejecutan con `node --test tests/js` (sin dependencias: usa el ejecutor de pruebas que trae Node).
const test = require("node:test");
const assert = require("node:assert/strict");
const Transporte = require("../../app/static/js/nucleo/transporte.js");

class SocketFalso {
  constructor() { this.connected = true; this.manejadores = {}; this.emitidos = []; this.desconectado = false; this.apagado = false; }
  on(evento, f) { this.manejadores[evento] = f; return this; }
  off() { this.manejadores = {}; this.apagado = true; }
  emit(evento, datos, ack) { this.emitidos.push([evento, datos]); if (typeof datos === "function") this.ackPendiente = datos; if (ack) this.ackPendiente = ack; }
  timeout() { return { emit: (evento, ack) => { this.emitidos.push([evento, "ack"]); this.ackPendiente = ack; } }; }
  disconnect() { this.connected = false; this.desconectado = true; }
  recibir(evento, datos) { if (this.manejadores[evento]) this.manejadores[evento](datos); }
  enviados(evento) { return this.emitidos.filter((e) => e[0] === evento); }
}

function armar(opciones = {}) {
  const socket = new SocketFalso();
  const avisos = [];
  const canvas = {
    width: 640, height: 480,
    getContext: () => ({ drawImage() {} }),
    toBlob(callback) { callback({ size: 1000 }); },
  };
  const video = { srcObject: null, videoWidth: 640, videoHeight: 480, play: async () => {} };
  const t = new Transporte({
    video, canvas, io: () => socket, payloadIniciar: () => ({ token: "t1" }), fpsMax: 1000, adaptar: false,
    hooks: new Proxy({}, { get: (_, nombre) => (...args) => avisos.push([nombre, ...args]) }), ...opciones,
  });
  return { t, socket, avisos, video, canvas };
}

const esperar = (ms = 15) => new Promise((r) => setTimeout(r, ms));

test("al conectar envía iniciar_sesion con el payload y no manda cuadros hasta que el servidor confirma", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("connect");
  assert.deepEqual(socket.enviados("iniciar_sesion"), [["iniciar_sesion", { token: "t1" }]]);
  await esperar();
  assert.equal(socket.enviados("frame").length, 0);
  socket.recibir("sesion_lista", {});
  await esperar();
  assert.equal(socket.enviados("frame").length, 1);
});

test("manda un cuadro a la vez: el siguiente sale solo cuando llega la respuesta del anterior", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar();
  await esperar();
  assert.equal(socket.enviados("frame").length, 1);          // sin respuesta no sale otro
  socket.recibir("frame_procesado", { count: 1 });
  await esperar();
  assert.equal(socket.enviados("frame").length, 2);
});

test("el aviso de cada cuadro trae los tiempos medidos", async () => {
  const { t, socket, avisos } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar();
  socket.recibir("frame_procesado", { count: 3 });
  const [, datos, meta] = avisos.find((a) => a[0] === "onFrame");
  assert.equal(datos.count, 3);
  assert.equal(meta.bytesSubida, 1000);
  assert.ok(meta.cicloMs >= 0 && meta.capturaMs >= 0 && meta.llegada > 0);
});

test("un error de cuadro puntual reanuda el envío en vez de dejar la sesión congelada", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar();
  assert.equal(socket.enviados("frame").length, 1);
  socket.recibir("error_frame", { mensaje: "x" });
  await esperar();
  assert.equal(socket.enviados("frame").length, 2);
});

test("iniciarSesion (serie siguiente) usa la misma conexión, pausa los cuadros y los reanuda al confirmar", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar();
  const antes = socket.enviados("frame").length;
  assert.equal(t.iniciarSesion(), true);
  assert.equal(socket.enviados("iniciar_sesion").length, 1);
  socket.recibir("frame_procesado", {});                      // respuesta en vuelo de la serie anterior
  await esperar();
  assert.equal(socket.enviados("frame").length, antes);       // pausado: no sale ningún cuadro nuevo
  socket.recibir("sesion_lista", {});
  await esperar();
  assert.equal(socket.enviados("frame").length, antes + 1);
});

test("finalizarSesion espera el acuse del servidor y resuelve con su respuesta", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  const promesa = t.finalizarSesion();
  assert.equal(socket.enviados("finalizar_sesion").length, 1);
  socket.ackPendiente(null, { guardado: true, repeticiones: 4, mensaje: "Resultado guardado (4 repeticiones)." });
  const { error, respuesta } = await promesa;
  assert.equal(error, null);
  assert.equal(respuesta.repeticiones, 4);
});

test("finalizarSesion sin conexión no se cuelga: resuelve con error", async () => {
  const { t } = armar();
  const { error } = await t.finalizarSesion();
  assert.ok(error);
});

test("cerrarTodo corta la conexión sin disparar los avisos de la sesión que se cierra y libera la cámara", async () => {
  const { t, socket, video } = armar();
  let detenidas = 0;
  t.stream = { getTracks: () => [{ stop: () => detenidas++ }], getVideoTracks: () => [] };
  video.srcObject = t.stream;
  t.conectar();
  socket.recibir("sesion_lista", {});
  t.cerrarTodo();
  assert.equal(socket.apagado, true);
  assert.equal(socket.desconectado, true);
  assert.equal(t.socket, null);
  assert.equal(t.stream, null);
  assert.equal(video.srcObject, null);
  assert.equal(detenidas, 1);
  assert.equal(t.conectado, false);
});

test("tras cerrar se puede volver a arrancar con estado limpio", async () => {
  const { t, socket } = armar();
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar();                                            // cuadro en vuelo
  t.cerrarConexion();
  const nuevo = new SocketFalso();
  t.io = () => nuevo;
  t.conectar();
  nuevo.recibir("sesion_lista", {});
  await esperar();
  assert.equal(nuevo.enviados("frame").length, 1);            // un cuadro en vuelo antes de cerrar no bloquea el arranque
});

test("abrirCamara pide la resolución ideal, reutiliza el stream y avisa si la cámara se pierde", async () => {
  const pedidos = [];
  let oyente;
  const dispositivos = { getUserMedia: async (c) => { pedidos.push(c); return {
    getVideoTracks: () => [{ addEventListener: (_, f) => { oyente = f; }, getSettings: () => ({ width: 640, frameRate: 30 }) }],
    getTracks: () => [] }; } };
  const { t, avisos } = armar({ dispositivos });
  const ajustes = await t.abrirCamara({ deviceId: "cam-2" });
  assert.deepEqual(pedidos[0].video.deviceId, { exact: "cam-2" });
  assert.deepEqual(pedidos[0].video.width, { ideal: 640 });
  assert.equal(ajustes.frameRate, 30);
  await t.abrirCamara();
  assert.equal(pedidos.length, 1);                            // ya hay stream: no pide otra vez
  oyente();
  assert.ok(avisos.some((a) => a[0] === "onCamaraPerdida"));
});

// ---- HU-28: varios cuadros en vuelo y calidad que se adapta a la conexion medida
test("con adaptacion hay hasta dos cuadros en vuelo sin esperar la respuesta del primero", async () => {
  const { t, socket } = armar({ adaptar: true });
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar(40);
  assert.equal(socket.enviados("frame").length, 2);                 // dos en vuelo, no tres: el tope inicial es 2
  socket.recibir("frame_procesado", { count: 0, tiempo_backend_ms: 30 });
  await esperar(20);
  assert.equal(socket.enviados("frame").length, 3);                 // al llegar una respuesta, sale otro
});

test("las respuestas de la serie anterior que llegan tarde no cuentan ni se toman por las de la nueva", async () => {
  const { t, socket, avisos } = armar({ adaptar: true });
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar(40);
  t.iniciarSesion();                                                // quedaron 2 cuadros en vuelo de la serie anterior
  socket.recibir("frame_procesado", { count: 9 });                  // tarde: se ignora
  socket.recibir("frame_procesado", { count: 9 });
  assert.equal(avisos.filter((a) => a[0] === "onFrame").length, 0);
  socket.recibir("sesion_lista", {});
  await esperar(40);
  socket.recibir("frame_procesado", { count: 1 });                  // este si es de la serie nueva
  assert.equal(avisos.filter((a) => a[0] === "onFrame").length, 1);
});

test("con una conexion lenta baja la calidad del JPEG y avisa si ya no hay mas que hacer", async () => {
  const calidades = [];
  const { t, socket, avisos, canvas } = armar({ adaptar: true, adaptacion: { cadaMs: 0, minMuestras: 2 } });
  canvas.toBlob = (cb, _tipo, calidad) => { calidades.push(calidad); cb({ size: 1000 }); };
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar(20);
  const reloj = performance.now;
  let ahora = 1000;
  performance.now = () => (ahora += 150);                           // ~6 respuestas por segundo
  try {
    for (let i = 0; i < 40; i++) { socket.recibir("frame_procesado", { count: 0, tiempo_backend_ms: 30 }); await esperar(2); }
  } finally { performance.now = reloj; }
  assert.ok(Math.min(...calidades) <= 0.5, `la calidad no bajo: ${calidades}`);
  assert.equal(avisos.some((a) => a[0] === "onConexionLenta" && a[1] === true), true);
  assert.ok(t.calidadJpeg >= 0.3);                                  // nunca por debajo del piso
});

test("al cerrar la conexion la adaptacion vuelve a sus valores de partida", async () => {
  const { t, socket } = armar({ adaptar: true });
  t.conectar();
  t.calidadJpeg = 0.3;
  t.cerrarConexion();
  assert.equal(t.calidadJpeg, 0.7);
  assert.equal(t._vuelo.length, 0);
});

test("al achicar la imagen por la conexion, el cuadro que sale es mas chico", async () => {
  const { t, socket, canvas } = armar({ adaptar: true, adaptacion: { cadaMs: 0, minMuestras: 2, escalas: [1, 0.5] } });
  t.video.videoWidth = 640; t.video.videoHeight = 480;
  t.conectar();
  socket.recibir("sesion_lista", {});
  await esperar(20);
  const reloj = performance.now;
  let ahora = 1000;
  performance.now = () => (ahora += 150);
  try {
    for (let i = 0; i < 80; i++) { socket.recibir("frame_procesado", { count: 0, tiempo_backend_ms: 30 }); await esperar(1); }
  } finally { performance.now = reloj; }
  assert.deepEqual([canvas.width, canvas.height], [320, 240]);
});

// ---- Pausa reversible del envío de cuadros (p. ej. «Ver ejemplo»): no cierra ni reinicia la sesión del servidor
test("pausarEnvio detiene los cuadros sin cerrar la sesión y reanudarEnvio los retoma", async () => {
  const { t, socket } = armar();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {}); await esperar();
  const antes = socket.enviados("frame").length;
  assert.ok(antes >= 1);
  t.pausarEnvio(); await esperar(40);
  assert.equal(socket.enviados("frame").length, antes);
  assert.equal(socket.enviados("finalizar_sesion").length, 0);
  assert.equal(socket.desconectado, false);
  t.reanudarEnvio(); await esperar(40);
  assert.ok(socket.enviados("frame").length > antes);
});

test("si «sesion_lista» llega con el envío en pausa, no salen cuadros hasta reanudar", async () => {
  const { t, socket } = armar();
  t.conectar(); socket.recibir("connect");
  t.pausarEnvio(); socket.recibir("sesion_lista", {}); await esperar(40);
  assert.equal(socket.enviados("frame").length, 0);
  t.reanudarEnvio(); await esperar(40);
  assert.ok(socket.enviados("frame").length >= 1);
});

test("reanudarEnvio antes de «sesion_lista» no manda cuadros: espera la confirmación del servidor", async () => {
  const { t, socket } = armar();
  t.conectar(); socket.recibir("connect");
  t.pausarEnvio(); t.reanudarEnvio(); await esperar(40);
  assert.equal(socket.enviados("frame").length, 0);
  socket.recibir("sesion_lista", {}); await esperar(40);
  assert.ok(socket.enviados("frame").length >= 1);
});

test("cerrarConexion quita la pausa: una conexión nueva envía cuadros", async () => {
  const { t, socket } = armar();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {});
  t.pausarEnvio(); t.cerrarConexion();
  socket.connected = true;                                    // el socket falso queda desconectado tras cerrarConexion; aquí se simula la conexión nueva
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {}); await esperar(40);
  assert.ok(socket.enviados("frame").length >= 1);
});

test("un cuadro que se estaba codificando cuando se pausó el envío no sale", async () => {
  const { t, socket, canvas } = armar();
  const toBlobSincrono = canvas.toBlob;
  let terminarCodificacion;
  canvas.toBlob = (callback) => { terminarCodificacion = () => callback({ size: 1000 }); };
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {}); await esperar();
  assert.ok(terminarCodificacion);                            // hay un cuadro codificándose
  t.pausarEnvio();
  terminarCodificacion();
  assert.equal(socket.enviados("frame").length, 0);
  assert.equal(t._vuelo.length, 0);
  canvas.toBlob = toBlobSincrono;
  t.reanudarEnvio(); await esperar(40);
  assert.ok(socket.enviados("frame").length >= 1);            // y al reanudar el envío no queda trabado
});

test("reanudarEnvio vuelve a poner en marcha un <video> que el navegador dejó detenido mientras estuvo oculto", async () => {
  let llamadas = 0;
  const { t, socket } = armar({ video: { paused: true, srcObject: {}, videoWidth: 640, videoHeight: 480, play: () => { llamadas++; return Promise.resolve(); } } });
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {}); await esperar();
  t.pausarEnvio();
  assert.equal(llamadas, 0);
  t.reanudarEnvio(); await esperar();
  assert.equal(llamadas, 1);
});

test("tras pausar y reanudar, la respuesta del cuadro que estaba en vuelo se descarta y la siguiente sí cuenta", async () => {
  const { t, socket, avisos } = armar();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", {}); await esperar();
  assert.equal(socket.enviados("frame").length, 1);          // un cuadro en vuelo
  t.pausarEnvio();
  t.reanudarEnvio(); await esperar();
  socket.recibir("frame_procesado", { count: 1 });          // respuesta del cuadro de antes de la pausa: se ignora
  socket.recibir("frame_procesado", { count: 2 });          // respuesta del cuadro nuevo
  const frames = avisos.filter((a) => a[0] === "onFrame");
  assert.equal(frames.length, 1);
  assert.equal(frames[0][1].count, 2);
});

test("con el envío en pausa ni siquiera se dibuja ni se codifica un cuadro", async () => {
  const { t, socket } = armar();
  let dibujados = 0;
  t.ctx.drawImage = () => { dibujados++; };
  t.conectar(); socket.recibir("connect");
  t.pausarEnvio(); socket.recibir("sesion_lista", {}); await esperar(40);   // «sesion_lista» programa el bucle, pero la pausa lo frena
  assert.equal(dibujados, 0);
  t.reanudarEnvio(); await esperar(40);
  assert.ok(dibujados >= 1);
});
