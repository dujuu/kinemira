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
    video, canvas, io: () => socket, payloadIniciar: () => ({ token: "t1" }), fpsMax: 1000,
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
