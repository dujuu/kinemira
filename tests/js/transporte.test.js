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

test("las opciones de Socket.IO (la zona de la persona mayor) viajan al abrir la conexión, junto con forceNew", () => {
  const recibidas = [];
  const socket = new SocketFalso();
  const { t } = armar({ io: (opciones) => { recibidas.push(opciones); return socket; }, opcionesIo: { query: { zona: "paciente" } } });
  t.conectar();
  assert.deepEqual(recibidas, [{ query: { zona: "paciente" }, forceNew: true }]);
});

test("sin opciones propias solo se pide forceNew (la pantalla del kinesiólogo no cambia)", () => {
  const recibidas = [];
  const socket = new SocketFalso();
  const { t } = armar({ io: (opciones) => { recibidas.push(opciones); return socket; } });
  t.conectar();
  assert.deepEqual(recibidas, [{ forceNew: true }]);
});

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

test("si se cierra todo mientras el navegador pide el permiso, la cámara que llega tarde se suelta y no queda prendida", async () => {
  let darCamara;
  const parada = [];
  const flujo = { getVideoTracks: () => [{ addEventListener() {}, getSettings: () => ({}) }], getTracks: () => [{ stop: () => parada.push("pista") }] };
  const dispositivos = { getUserMedia: () => new Promise((resolver) => { darCamara = () => resolver(flujo); }) };
  const { t, video } = armar({ dispositivos });
  const pedido = t.abrirCamara();
  t.cerrarTodo();                                              // «Detener» mientras la persona decide si permite la cámara
  darCamara();                                                 // el permiso llega tarde
  await assert.rejects(pedido, (e) => e.name === "AbortError");
  assert.deepEqual(parada, ["pista"]);
  assert.equal(t.stream, null);
  assert.equal(video.srcObject, null);
});

test("si el servidor no confirma la sesion a tiempo se avisa, y si responde (o llega un error) no se avisa", async () => {
  const sinRespuesta = armar({ esperaSesionMs: 20 });
  sinRespuesta.t.conectar();
  sinRespuesta.socket.recibir("connect");
  await esperar(60);
  assert.equal(sinRespuesta.avisos.filter((a) => a[0] === "onSesionSinRespuesta").length, 1);

  const conRespuesta = armar({ esperaSesionMs: 20 });
  conRespuesta.t.conectar();
  conRespuesta.socket.recibir("connect");
  conRespuesta.socket.recibir("sesion_lista", {});
  await esperar(60);
  assert.equal(conRespuesta.avisos.filter((a) => a[0] === "onSesionSinRespuesta").length, 0);

  const conError = armar({ esperaSesionMs: 20 });
  conError.t.conectar();
  conError.socket.recibir("connect");
  conError.socket.recibir("error_sesion", { mensaje: "x" });
  await esperar(60);
  assert.equal(conError.avisos.filter((a) => a[0] === "onSesionSinRespuesta").length, 0);
  assert.equal(conError.avisos.filter((a) => a[0] === "onErrorSesion").length, 1);
});

test("la serie siguiente (iniciarSesion) tambien espera la confirmacion con plazo", async () => {
  const { t, socket, avisos } = armar({ esperaSesionMs: 20 });
  t.conectar();
  socket.recibir("sesion_lista", {});
  t.iniciarSesion();
  await esperar(60);
  assert.equal(avisos.filter((a) => a[0] === "onSesionSinRespuesta").length, 1);
});

test("al reconectar se descartan los cuadros que estaban en vuelo (no se contestaran) y se avisa de la reconexion", async () => {
  const { t, socket, avisos } = armar({ adaptar: true });
  t.conectar();
  socket.recibir("connect");
  socket.recibir("sesion_lista", {});
  await esperar();
  assert.ok(t._vuelo.length >= 1);                               // hay cuadros enviados sin respuesta
  socket.recibir("disconnect", "transport close");
  socket.recibir("connect");                                     // Socket.IO reconecta solo
  assert.deepEqual(t._vuelo, []);                                // si no, el canal se creeria lleno y no saldria ningun cuadro
  assert.ok(avisos.some((a) => a[0] === "onReconectado"));
  assert.ok(avisos.some((a) => a[0] === "onDesconexion" && a[1] === "transport close"));
  socket.recibir("sesion_lista", {});
  await esperar();
  assert.ok(socket.enviados("frame").length >= 2);               // y vuelve a mandar cuadros
});

test("si el servidor cierra la conexion Socket.IO no reconecta solo: se pide", () => {
  const { t, socket } = armar();
  let reconexiones = 0;
  socket.connect = () => { reconexiones++; };
  t.conectar();
  socket.recibir("disconnect", "transport close");
  assert.equal(reconexiones, 0);                                 // ese motivo ya se reintenta solo
  socket.recibir("disconnect", "io server disconnect");
  assert.equal(reconexiones, 1);
});

test("sin serie en curso (payloadIniciar devuelve null) la conexion no abre ninguna sesion", () => {
  let carga = null;
  const { t, socket } = armar({ payloadIniciar: () => carga });
  t.conectar();
  socket.recibir("connect");
  assert.equal(socket.enviados("iniciar_sesion").length, 0);
  carga = { token: "t2" };
  assert.equal(t.iniciarSesion(), true);
  assert.equal(socket.enviados("iniciar_sesion").length, 1);
});

test("los rechazos y fallos al conectar se avisan (la sesion vencio o no hay red)", () => {
  const { t, socket, avisos } = armar();
  t.conectar();
  socket.recibir("connect_error", new Error("no autenticado"));
  assert.ok(avisos.some((a) => a[0] === "onErrorConexion" && a[1].message === "no autenticado"));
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

// ------------------------------------------------------------------------------- grabación del video (nucleo/grabador.js)
// El transporte no sabe grabar: recibe una fábrica de grabadores y una función de subida (`grabacion`), y las mueve junto con la sesión.
const FLUJO = { id: "flujo-de-la-camara", getTracks: () => [], getVideoTracks: () => [] };

function grabacionFalsa(falla = {}, bitacora = []) {
  const creados = [];
  const subidas = [];
  const grabacion = {
    crear(maxSegundos, alCortar) {
      if (falla.crear) throw new Error("no se pudo crear");
      const g = {
        maxSegundos, alCortar, llamadas: [],
        iniciar(flujo) { this.llamadas.push(["iniciar", flujo]); if (falla.iniciar) throw new Error("no arranca"); return !falla.sinSoporte; },
        pausar() { this.llamadas.push(["pausar"]); if (falla.pausar) throw new Error("no pausa"); },
        reanudar() { this.llamadas.push(["reanudar"]); },
        detener() { this.llamadas.push(["detener"]); bitacora.push("detener"); return falla.detener ? Promise.reject(new Error("no cierra")) : Promise.resolve(falla.sinNada ? null : { blob: { size: 5 }, mime: "video/webm", duracion: 3.2 }); },
      };
      creados.push(g);
      return g;
    },
    subir(datos) { subidas.push(datos); return falla.subir === "nunca" ? new Promise(() => {}) : falla.subir ? Promise.reject(new Error("sin red")) : Promise.resolve(true); },
  };
  return { grabacion, creados, subidas };
}

const CON_TICKET = (ticket = "tk-1", max = 90) => ({ grabacion: { ticket, max_segundos: max } });

function armarGrabando(falla = {}) {
  const f = grabacionFalsa(falla);
  const a = armar({ grabacion: f.grabacion });
  a.t.stream = FLUJO;                                       // la cámara ya está abierta
  return { ...a, ...f };
}

test("«sesion_lista» con ticket empieza a grabar el flujo de la cámara y lo avisa; sin ticket no graba nada", () => {
  const { t, socket, creados, avisos } = armarGrabando();
  t.conectar(); socket.recibir("connect");
  socket.recibir("sesion_lista", {});                       // el paciente no autoriza video: el servidor no manda ticket
  assert.equal(creados.length, 0);
  socket.recibir("sesion_lista", CON_TICKET("tk-1", 90));
  assert.equal(creados.length, 1);
  assert.equal(creados[0].maxSegundos, 90);
  assert.deepEqual(creados[0].llamadas, [["iniciar", FLUJO]]);
  assert.deepEqual(avisos.filter((a) => a[0] === "onGrabando"), [["onGrabando", true]]);
});

test("sin fábrica de grabadores, sin cámara abierta o sin soporte en el navegador no se graba ni se avisa", () => {
  const sinOpcion = armar();
  sinOpcion.t.stream = FLUJO;
  sinOpcion.t.conectar(); sinOpcion.socket.recibir("sesion_lista", CON_TICKET());
  assert.equal(sinOpcion.avisos.filter((a) => a[0] === "onGrabando").length, 0);

  const sinCamara = armarGrabando();
  sinCamara.t.stream = null;
  sinCamara.t.conectar(); sinCamara.socket.recibir("sesion_lista", CON_TICKET());
  assert.equal(sinCamara.creados.length, 0);

  const sinSoporte = armarGrabando({ sinSoporte: true });                  // Safari viejo: iniciar() dice que no
  sinSoporte.t.conectar(); sinSoporte.socket.recibir("sesion_lista", CON_TICKET());
  assert.equal(sinSoporte.avisos.filter((a) => a[0] === "onGrabando").length, 0);
});

test("si grabar falla de cualquier manera, el envío de cuadros arranca igual y nada se corta", async () => {
  for (const falla of [{ crear: true }, { iniciar: true }, { sinSoporte: true }]) {
    const { t, socket, avisos } = armarGrabando(falla);
    t.conectar(); socket.recibir("connect");
    assert.doesNotThrow(() => socket.recibir("sesion_lista", CON_TICKET()), JSON.stringify(falla));
    await esperar();
    assert.ok(socket.enviados("frame").length >= 1, JSON.stringify(falla));
    assert.ok(avisos.some((a) => a[0] === "onSesionLista"), JSON.stringify(falla));
    assert.equal(avisos.filter((a) => a[0] === "onGrabando" && a[1] === true).length, 0, JSON.stringify(falla));
  }
});

test("grabar no toca los cuadros: salen los mismos, con o sin grabación", async () => {
  const sin = armar();
  sin.t.stream = FLUJO;
  const con = armarGrabando();
  for (const a of [sin, con]) { a.t.conectar(); a.socket.recibir("connect"); a.socket.recibir("sesion_lista", CON_TICKET()); await esperar(); a.socket.recibir("frame_procesado", { count: 1 }); await esperar(); }
  assert.equal(con.socket.enviados("frame").length, sin.socket.enviados("frame").length);
  assert.deepEqual(con.socket.enviados("frame")[0][1], sin.socket.enviados("frame")[0][1]);
});

test("la pausa del envío (Ver ejemplo) pausa la grabación y al seguir la reanuda: el ejemplo no queda en el video", () => {
  const { t, socket, creados } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET());
  t.pausarEnvio();
  t.reanudarEnvio();
  assert.deepEqual(creados[0].llamadas.map((l) => l[0]), ["iniciar", "pausar", "reanudar"]);
});

test("una pausa pedida antes de que llegue «sesion_lista» deja la grabación en pausa desde el principio", () => {
  const { t, socket, creados } = armarGrabando();
  t.conectar(); socket.recibir("connect");
  t.pausarEnvio();
  socket.recibir("sesion_lista", CON_TICKET());
  assert.deepEqual(creados[0].llamadas.map((l) => l[0]), ["iniciar", "pausar"]);
  t.reanudarEnvio();
  assert.deepEqual(creados[0].llamadas.map((l) => l[0]), ["iniciar", "pausar", "reanudar"]);
});

test("pausar o reanudar la grabación no puede romper la pausa del envío aunque el grabador falle", () => {
  const { t, socket } = armarGrabando({ pausar: true });
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET());
  assert.doesNotThrow(() => { t.pausarEnvio(); t.reanudarEnvio(); });
  assert.equal(t._pausaPersona, false);
});

test("finalizarSesion detiene la grabación y la sube con su ticket, sin esperar la subida ni demorar el acuse", async () => {
  const { t, socket, creados, subidas, avisos } = armarGrabando({ subir: "nunca" });      // la subida no termina nunca
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET("tk-7"));
  const cierre = t.finalizarSesion();
  socket.ackPendiente(null, { guardado: true, logro: null });
  const { error, respuesta } = await cierre;                                              // el acuse llega aunque la subida siga colgada
  assert.equal(error, null);
  assert.equal(respuesta.guardado, true);
  await esperar();
  assert.deepEqual(creados[0].llamadas.map((l) => l[0]), ["iniciar", "detener"]);
  assert.equal(subidas.length, 1);
  assert.deepEqual({ ticket: subidas[0].ticket, mime: subidas[0].mime, duracion: subidas[0].duracion, bytes: subidas[0].blob.size },
                   { ticket: "tk-7", mime: "video/webm", duracion: 3.2, bytes: 5 });
  assert.deepEqual(avisos.filter((a) => a[0] === "onGrabando"), [["onGrabando", true], ["onGrabando", false]]);
});

test("si el grabador se corta solo por su máximo, el aviso «se está grabando» se apaga y lo grabado se sube al cerrar la serie", async () => {
  const { t, socket, creados, subidas, avisos } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET("tk-9", 5));
  assert.deepEqual(avisos.filter((a) => a[0] === "onGrabando"), [["onGrabando", true]]);
  creados[0].alCortar();                                                                  // el grabador llegó a max_segundos
  assert.deepEqual(avisos.filter((a) => a[0] === "onGrabando"), [["onGrabando", true], ["onGrabando", false]]);
  assert.equal(subidas.length, 0);                                                        // la subida sigue siendo al terminar la serie
  const cierre = t.finalizarSesion();
  socket.ackPendiente(null, { guardado: true, logro: null });
  await cierre;
  await esperar();
  assert.equal(subidas.length, 1);
  assert.equal(subidas[0].ticket, "tk-9");
});

test("el corte de la grabación de una serie anterior no apaga el aviso de la serie nueva, y un aviso que falla no rompe nada", () => {
  const { t, socket, creados, avisos } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET("tk-1"));
  socket.recibir("sesion_lista", CON_TICKET("tk-2"));                                     // serie nueva: la anterior se cierra y se sube
  assert.equal(creados.length, 2);
  creados[0].alCortar();                                                                  // un corte tardío de la primera
  assert.deepEqual(avisos.filter((a) => a[0] === "onGrabando").slice(-1), [["onGrabando", true]]);
  const roto = armar({ grabacion: grabacionFalsa().grabacion, hooks: { onGrabando(activo) { if (!activo) throw new Error("la pantalla falló"); } } });
  roto.t.stream = FLUJO;
  roto.t.conectar(); roto.socket.recibir("connect"); roto.socket.recibir("sesion_lista", CON_TICKET("tk-3"));
  const g = roto.t._grabando.grabador;
  assert.doesNotThrow(() => g.alCortar());
});

test("una subida que falla (red caída, rechazo) no se nota ni deja errores sueltos", async () => {
  const { t, socket, subidas } = armarGrabando({ subir: "falla" });
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET());
  const cierre = t.finalizarSesion();
  socket.ackPendiente(null, { guardado: true });
  await cierre;
  await esperar(30);                                         // si la promesa rechazada quedara sin atender, Node cortaría la prueba
  assert.equal(subidas.length, 1);

  const f = armarGrabando({ detener: true });                // el grabador mismo no logra cerrar
  f.t.conectar(); f.socket.recibir("connect"); f.socket.recibir("sesion_lista", CON_TICKET());
  f.t.cerrarTodo();
  await esperar(30);
  assert.equal(f.subidas.length, 0);
});

test("lo que el grabador no logró grabar no se sube", async () => {
  const { t, socket, subidas } = armarGrabando({ sinNada: true });
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET());
  t.cerrarTodo();
  await esperar(30);
  assert.equal(subidas.length, 0);
});

test("una serie nueva en la misma conexión sube la anterior con SU ticket y graba la nueva con el ticket nuevo", async () => {
  const { t, socket, creados, subidas } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET("tk-1"));
  assert.equal(t.iniciarSesion(), true);                     // la serie siguiente: se cierra la anterior antes de que el servidor confirme
  await esperar(30);
  assert.deepEqual(subidas.map((s) => s.ticket), ["tk-1"]);
  socket.recibir("sesion_lista", CON_TICKET("tk-2"));
  assert.equal(creados.length, 2);
  t.cerrarTodo();
  await esperar(30);
  assert.deepEqual(subidas.map((s) => s.ticket), ["tk-1", "tk-2"]);
});

test("si la conexión se reinicia sin cerrar la serie, la grabación anterior se sube antes de empezar la nueva", async () => {
  const { t, socket, creados, subidas } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET("tk-1"));
  socket.recibir("sesion_lista", CON_TICKET("tk-2"));        // el servidor confirma otra sesión (reconexión): ya no es la misma serie
  await esperar(30);
  assert.deepEqual(subidas.map((s) => s.ticket), ["tk-1"]);
  assert.equal(creados.length, 2);
});

test("cerrar todo (cámara perdida, salir de la pantalla) sube lo grabado una sola vez", async () => {
  const { t, socket, creados, subidas, avisos } = armarGrabando();
  t.conectar(); socket.recibir("connect"); socket.recibir("sesion_lista", CON_TICKET());
  t.cerrarConexion();
  t.cerrarCamara();
  t.cerrarTodo();
  await esperar(30);
  assert.equal(subidas.length, 1);
  assert.equal(creados[0].llamadas.filter((l) => l[0] === "detener").length, 1);
  assert.equal(avisos.filter((a) => a[0] === "onGrabando" && a[1] === false).length, 1);
});

test("cerrar la cámara por sí sola también detiene la grabación antes de soltar el flujo", () => {
  const orden = [];
  const f = grabacionFalsa({}, orden);
  const a = armar({ grabacion: f.grabacion });
  a.t.stream = { getTracks: () => [{ stop: () => orden.push("pista") }], getVideoTracks: () => [] };
  a.t.conectar(); a.socket.recibir("sesion_lista", CON_TICKET());
  a.t.cerrarCamara();
  assert.deepEqual(orden, ["detener", "pista"]);
});
