// Pruebas del ejecutor del recorrido (app/static/js/capsula/ejecutor.js) con transporte, servidor, reloj y vista falsos.
const test = require("node:test");
const assert = require("node:assert/strict");
const Ejecutor = require("../../app/static/js/capsula/ejecutor.js");
const M = require("../../app/static/js/capsula/maquina.js");

const camara = (extra = {}) => ({ tipo: "camara", series: 2, lados: 1, cantidad: 3, unidad: "repeticiones", objetivo_camara: 3, descanso_seg: 20, tipo_evaluacion: "sit_to_stand", video: null, ...extra });
const tiempo = (extra = {}) => ({ tipo: "tiempo", series: 1, lados: 1, cantidad: 10, unidad: "segundos", descanso_seg: 0, video: null, ...extra });
const declarado = (extra = {}) => ({ tipo: "declarado", series: 1, lados: 1, cantidad: 10, unidad: "pasos", descanso_seg: 0, video: null, ...extra });
const plan = (...pasos) => ({ pasos, extension_descanso_seg: 30, max_extensiones: 3 });

function armar(planObjeto, opciones = {}) {
  let ahora = 0;
  let nToken = 0;
  const llamadas = [];
  const vista = { renders: [], errores: [], terminada: 0, detenida: 0, cuadros: [], inicios: 0, cierres: [], alIniciarSerie() { this.inicios++; },
                  alCerrarSerie(r) { this.cierres.push(r); }, render(v) { this.renders.push(v); }, error(t) { this.errores.push(t); },
                  alTerminar() { this.terminada++; }, alDetener() { this.detenida++; }, alCuadro(d) { this.cuadros.push(d); } };
  const transporte = {
    hooks: {}, socket: null, aperturas: 0, conexiones: 0, reinicios: 0, finalizaciones: 0, cierres: 0, cierresConexion: 0,
    async abrirCamara() { this.aperturas++; if (opciones.camaraFalla) throw new Error("denegada"); return {}; },
    conectar() { this.conexiones++; this.socket = {}; this.payload = this.payloadIniciar(); },
    iniciarSesion() { this.reinicios++; this.payload = this.payloadIniciar(); return true; },
    async finalizarSesion() { this.finalizaciones++; return { error: null, respuesta: { guardado: true, logro: opciones.logro || null } }; },
    cerrarTodo() { this.cierres++; this.socket = null; }, cerrarConexion() { this.cierresConexion++; this.socket = null; },
  };
  const relojes = [];
  const reloj = { cada: (f, ms) => { relojes.push({ f, ms, activo: true }); return relojes.length - 1; }, parar: (id) => { relojes[id].activo = false; } };
  const fetch = async (url, init) => {
    const cuerpo = JSON.parse(init.body);
    llamadas.push({ url, cuerpo, csrf: init.headers["X-CSRFToken"] });
    if (opciones.fetchFalla) return { ok: false, json: async () => ({}) };
    return { ok: true, json: async () => (url.endsWith("/paso") ? { guardado: true, logro: opciones.logro || null } : { token: `tok-${++nToken}` }) };
  };
  const e = new Ejecutor({ plan: planObjeto, modo: "autoguiado", transporte, vista, urlToken: "/mi/sesion/token", urlPaso: "/mi/sesion/paso",
    csrf: "csrf-1", ahora: () => ahora, fetch, reloj });
  return { e, vista, transporte, llamadas, relojes, avanzar: (ms) => { ahora += ms; }, poner: (ms) => { ahora = ms; } };
}

const reposo = () => new Promise((r) => setImmediate(r));

test("paso declarado: pide el token al empezar la serie y guarda lo declarado al pulsar Termine", async () => {
  const { e, vista, transporte, llamadas } = armar(plan(declarado()));
  await e.empezar();
  await e.comenzar();
  assert.deepEqual(llamadas[0], { url: "/mi/sesion/token", cuerpo: { indice: 0, serie: 1, lado: 1 }, csrf: "csrf-1" });
  await e.termine();
  assert.deepEqual(llamadas[1], { url: "/mi/sesion/paso", cuerpo: { token: "tok-1" }, csrf: "csrf-1" });
  assert.equal(vista.terminada, 1);
  assert.equal(transporte.cierres, 1);
  assert.equal(transporte.aperturas, 0);                                         // nunca se prendio la camara
});

test("paso de tiempo: corre un temporizador solo mientras dura y guarda al llegar a cero", async () => {
  const { e, llamadas, relojes, poner } = armar(plan(tiempo()));
  await e.empezar();
  assert.equal(relojes.length, 0);                                               // presentando: sin temporizador
  poner(1000);
  await e.comenzar();
  assert.equal(relojes.length, 1);
  assert.equal(relojes[0].activo, true);
  poner(10999);
  await e.tick();
  assert.equal(llamadas.filter((l) => l.url === "/mi/sesion/paso").length, 0);
  poner(11000);
  await e.tick();
  assert.equal(llamadas.filter((l) => l.url === "/mi/sesion/paso").length, 1);
  assert.equal(relojes[0].activo, false);                                        // termino: se apaga el temporizador
});

test("con camara: abre la camara y la conexion con el token, cierra la serie al llegar al objetivo y descansa", async () => {
  const { e, transporte, vista, llamadas } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  assert.equal(transporte.aperturas, 1);
  assert.equal(transporte.conexiones, 1);
  assert.deepEqual(transporte.payload, { token: "tok-1", tipo_ejercicio: "sit_to_stand", usar_filtro: true, modo_overlay: true });
  transporte.hooks.onFrame({ count: 2, detectado: true });
  assert.equal(e.vm.conteo, 2);
  assert.equal(vista.cuadros.length, 1);                                         // la vista recibe los datos de cada cuadro
  transporte.hooks.onFrame({ count: 3 });
  await reposo();
  assert.equal(transporte.finalizaciones, 1);                                    // el servidor guarda la serie
  assert.equal(e.vm.fase, M.FASE.DESCANSANDO);
  assert.equal(llamadas.filter((l) => l.url === "/mi/sesion/paso").length, 0);   // con camara no se guarda por /paso
});

test("la serie siguiente reutiliza la camara y la conexion con un token nuevo", async () => {
  const { e, transporte, poner } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onFrame({ count: 3 });
  await reposo();
  poner(20000);
  await e.tick();                                                                // termina el descanso de 20 s
  await reposo();
  assert.equal(e.vm.serie, 2);
  assert.equal(transporte.aperturas, 1);
  assert.equal(transporte.conexiones, 1);
  assert.equal(transporte.reinicios, 1);
  assert.equal(transporte.payload.token, "tok-2");
});

test("un cuadro que llega fuera de la ejecucion (presentando o descansando) no cuenta", async () => {
  const { e, transporte } = armar(plan(camara()));
  await e.empezar();
  transporte.hooks.onFrame({ count: 9 });
  assert.equal(e.vm.conteo, 0);
});

test("detener en plena serie con camara guarda lo realizado y cierra todo", async () => {
  const { e, transporte, vista } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onFrame({ count: 1 });
  await e.detener();
  assert.equal(transporte.finalizaciones, 1);
  assert.equal(transporte.cierres, 1);
  assert.equal(vista.detenida, 1);
});

test("detener durante el descanso no abre ni cierra sesiones, solo corta", async () => {
  const { e, transporte, vista } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onFrame({ count: 3 });
  await reposo();
  const antes = transporte.finalizaciones;
  await e.detener();
  assert.equal(transporte.finalizaciones, antes);
  assert.equal(vista.detenida, 1);
});

test("si la camara no se puede usar avisa en simple, sigue como declarado y guarda como declarado", async () => {
  const { e, vista, llamadas, transporte } = armar(plan(camara({ series: 1 })), { camaraFalla: true });
  await e.empezar();
  await e.comenzar();
  await reposo();
  assert.equal(vista.errores.length, 1);
  assert.match(vista.errores[0], /No pudimos usar la cámara/);
  assert.equal(e.vm.sinCamara, true);
  assert.deepEqual(llamadas.at(-1).cuerpo, { indice: 0, serie: 1, lado: 1, sin_camara: true });
  await e.termine();
  const paso = llamadas.find((l) => l.url === "/mi/sesion/paso");
  assert.ok(paso);
  assert.equal(transporte.conexiones, 0);
});

test("si el servidor no entrega el token no se rompe: avisa y la persona puede seguir o detener", async () => {
  const { e, vista } = armar(plan(declarado()), { fetchFalla: true });
  await e.empezar();
  await e.comenzar();
  await reposo();
  await e.termine();
  assert.ok(vista.errores.length >= 1);
  assert.match(vista.errores[0], /No pudimos guardar/);
  assert.equal(vista.terminada, 1);
});

test("tras detener o terminar el ejecutor ya no reacciona", async () => {
  const { e, vista } = armar(plan(declarado()));
  await e.empezar();
  await e.detener();
  const renders = vista.renders.length;
  await e.comenzar();
  await e.tick();
  assert.equal(vista.renders.length, renders);
});

test("modo supervisado: el profesional salta un ejercicio sin guardar nada de el y el recorrido sigue", async () => {
  const p = { ...plan(declarado(), declarado()), permite_saltar: true };
  const { e, llamadas, vista } = armar(p);
  await e.empezar();
  await e.comenzar();
  await e.saltarPaso();
  assert.equal(e.vm.numero, 2);
  assert.equal(llamadas.filter((l) => l.url === "/mi/sesion/paso").length, 0);
  assert.equal(vista.detenida, 0);
});

test("avisa a la guia cuando empieza y cuando cierra cada serie, y el logro llega solo al cerrar la ultima serie del ejercicio", async () => {
  const { e, vista } = armar(plan(camara({ series: 2 })), { logro: "Hoy hiciste más que la vez pasada." });
  await e.empezar(); await e.comenzar();
  assert.equal(vista.inicios, 1);
  await e._despachar({ tipo: "cuadro", conteo: 3 });                              // 1.ª serie
  await reposo();
  assert.deepEqual(vista.cierres[0], { logro: "Hoy hiciste más que la vez pasada.", ultima: false });
  assert.equal(vista.inicios, 1);
  await e._despachar({ tipo: "tick" });
});

test("en un paso de tiempo o declarado el logro viene en la respuesta del servidor", async () => {
  const { e, vista } = armar(plan(declarado()), { logro: "Completaste el ejercicio. ¡Buen trabajo!" });
  await e.empezar(); await e.comenzar(); await e.termine();
  assert.deepEqual(vista.cierres[0], { logro: "Completaste el ejercicio. ¡Buen trabajo!", ultima: true });
});

test("si guardar falla no hay logro (no se felicita lo que no quedo guardado)", async () => {
  const { e, vista } = armar(plan(declarado()), { fetchFalla: true });
  await e.empezar(); await e.comenzar(); await e.termine();
  assert.equal(vista.cierres[0].logro, null);
});
