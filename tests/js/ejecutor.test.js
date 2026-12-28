// Pruebas del ejecutor del recorrido (app/static/js/capsula/ejecutor.js) con transporte, servidor, reloj y vista falsos.
const test = require("node:test");
const assert = require("node:assert/strict");
const Ejecutor = require("../../app/static/js/capsula/ejecutor.js");
const M = require("../../app/static/js/capsula/maquina.js");

const camara = (extra = {}) => ({ tipo: "camara", series: 2, lados: 1, cantidad: 3, unidad: "repeticiones", objetivo_camara: 3, descanso_seg: 20, tipo_evaluacion: "sit_to_stand", video: null, ...extra });
const tiempo = (extra = {}) => ({ tipo: "tiempo", series: 1, lados: 1, cantidad: 10, unidad: "segundos", descanso_seg: 0, video: null, ...extra });
const declarado = (extra = {}) => ({ id_item: 70, tipo: "declarado", series: 1, lados: 1, cantidad: 10, unidad: "pasos", descanso_seg: 0, video: null, ...extra });
const plan = (...pasos) => ({ pasos, extension_descanso_seg: 30, max_extensiones: 3 });

function armar(planObjeto, opciones = {}) {
  let ahora = 0;
  let nToken = 0;
  const llamadas = [];
  const vista = { renders: [], errores: [], terminada: 0, detenida: 0, cuadros: [], inicios: 0, cierres: [], pausas: 0, reanudadas: 0,
                  alIniciarSerie() { this.inicios++; }, alCerrarSerie(r) { this.cierres.push(r); }, render(v) { this.renders.push(v); },
                  error(t) { this.errores.push(t); }, alTerminar() { this.terminada++; }, alDetener() { this.detenida++; }, alInterrumpir(codigo) { this.interrupciones.push(codigo); }, interrupciones: [],
                  alCuadro(d) { this.cuadros.push(d); }, alCorte(estado) { this.cortes.push(estado); }, cortes: [], alPausar() { this.pausas++; }, alReanudar() { this.reanudadas++; } };
  const transporte = {
    hooks: {}, socket: null, aperturas: 0, conexiones: 0, reinicios: 0, finalizaciones: 0, cierres: 0, cierresConexion: 0,
    enPausa: false, pausasEnvio: 0, reanudaciones: 0,
    async abrirCamara() { this.aperturas++; if (opciones.camaraFalla) throw opciones.errorCamara || new Error("denegada"); return {}; },
    cerrarCamara() { this.camarasCerradas = (this.camarasCerradas || 0) + 1; },
    conectar() { this.conexiones++; this.socket = {}; this.payload = this.payloadIniciar(); },
    iniciarSesion() { this.reinicios++; this.payload = this.payloadIniciar(); return true; },
    async finalizarSesion() { this.finalizaciones++; return { error: null, respuesta: { guardado: true, logro: opciones.logro || null } }; },
    cerrarTodo() { this.cierres++; this.socket = null; }, cerrarConexion() { this.cierresConexion++; this.socket = null; this.enPausa = false; },
    pausarEnvio() { this.enPausa = true; this.pausasEnvio++; }, reanudarEnvio() { this.enPausa = false; this.reanudaciones++; },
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
    csrf: "csrf-1", ahora: () => ahora, fetch, reloj, esperasReintentoMs: opciones.esperas || [] });
  return { e, vista, transporte, llamadas, relojes, avanzar: (ms) => { ahora += ms; }, poner: (ms) => { ahora = ms; } };
}

const reposo = () => new Promise((r) => setImmediate(r));

test("paso declarado: pide el token al empezar la serie y guarda lo declarado al pulsar Termine", async () => {
  const { e, vista, transporte, llamadas } = armar(plan(declarado()));
  await e.empezar();
  await e.comenzar();
  assert.deepEqual(llamadas[0], { url: "/mi/sesion/token", cuerpo: { indice: 0, serie: 1, lado: 1, id_item: 70 }, csrf: "csrf-1" });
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

// ------------------------------------------------------------------ pausar / reanudar el ejercicio en curso
test("pausar un paso de tiempo detiene el temporizador y reanudar lo vuelve a armar", async () => {
  const { e, vista, relojes, poner } = armar(plan(tiempo()));
  await e.empezar(); poner(1000); await e.comenzar();
  assert.equal(relojes.length, 1);
  await e.pausar();
  assert.equal(relojes[0].activo, false);
  assert.equal(vista.pausas, 1);
  assert.equal(e.vm.pausado, true);
  poner(9000); await e.reanudar();
  assert.equal(e.vm.segundosTiempo, 10);                                 // los 8 s de pausa no se descuentan
  assert.equal(relojes.length, 2);
  assert.equal(relojes[1].activo, true);
  assert.equal(vista.reanudadas, 1);
});

test("pausar un paso de cámara corta el envío sin cerrar la sesión y los cuadros que lleguen no cuentan", async () => {
  const { e, transporte } = armar(plan(camara()));
  await e.empezar(); await e.comenzar(); await reposo();
  transporte.hooks.onFrame({ count: 1 });
  await e.pausar();
  assert.equal(transporte.enPausa, true);
  assert.equal(transporte.finalizaciones, 0);
  assert.equal(transporte.cierresConexion, 0);
  transporte.hooks.onFrame({ count: 3 }); await reposo();               // objetivo 3: sin pausa cerraría la serie
  assert.equal(e.estado.conteo, 1);
  assert.equal(transporte.finalizaciones, 0);
  await e.reanudar();
  assert.equal(transporte.enPausa, false);
  transporte.hooks.onFrame({ count: 3 }); await reposo();
  assert.equal(transporte.finalizaciones, 1);
});

test("pausar antes de que la cámara esté lista deja el envío en pausa cuando por fin se abre", async () => {
  const { e, transporte } = armar(plan(camara()));
  await e.empezar();
  const p = e.comenzar();                                                // sin esperarlo: _abrirSerie sigue pidiendo token y cámara
  await e.pausar();
  await p; await reposo();
  assert.equal(transporte.enPausa, true);
  assert.equal(transporte.reanudaciones, 0);
});

test("pausar y reanudar repetido no duplica efectos", async () => {
  const { e, vista, transporte } = armar(plan(camara()));
  await e.empezar(); await e.comenzar(); await reposo();
  await e.pausar(); await e.pausar(); await e.pausar();
  assert.equal(vista.pausas, 1);
  assert.equal(transporte.pausasEnvio, 1);
  const reanudaciones = transporte.reanudaciones;
  await e.reanudar(); await e.reanudar(); await e.reanudar();
  assert.equal(vista.reanudadas, 1);
  assert.equal(transporte.reanudaciones, reanudaciones + 1);
});

test("un paso declarado ignora pausar", async () => {
  const { e, vista, transporte } = armar(plan(declarado()));
  await e.empezar(); await e.comenzar();
  await e.pausar();
  assert.equal(vista.pausas, 0);
  assert.equal(e.vm.pausado, false);
  assert.equal(transporte.pausasEnvio, 0);                               // ni siquiera toca el transporte
});

test("detener en pausa guarda lo hecho y cierra todo", async () => {
  const { e, vista, transporte } = armar(plan(camara()));
  await e.empezar(); await e.comenzar(); await reposo();
  transporte.hooks.onFrame({ count: 1 });
  await e.pausar();
  await e.detener();
  assert.equal(transporte.finalizaciones, 1);
  assert.equal(vista.detenida, 1);
  assert.equal(transporte.cierres, 1);
});

test("saltar el ejercicio en pausa no deja congelado al siguiente", async () => {
  const { e, transporte } = armar({ ...plan(camara(), camara()), permite_saltar: true });
  await e.empezar(); await e.comenzar(); await reposo();
  await e.pausar();
  assert.equal(transporte.enPausa, true);
  await e.saltarPaso();                                                  // la máquina quita la pausa sin avisar con REANUDAR
  await e.comenzar(); await reposo();
  assert.equal(e.vm.numero, 2);
  assert.equal(transporte.enPausa, false);
});

test("volver a la pestaña durante la pausa no termina ni cuenta", async () => {
  const { e, vista, poner } = armar(plan(tiempo()));
  await e.empezar(); poner(1000); await e.comenzar();
  poner(4000); await e.pausar();
  poner(60000); await e.tick();
  assert.equal(e.estado.fase, "ejecutando");
  assert.equal(vista.terminada, 0);
  assert.equal(e.vm.segundosTiempo, 7);                                  // quedan los 7 s que faltaban al pausar
});

test("perder la cámara en pausa quita la pausa, cierra la conexión y sigue como declarado", async () => {
  const { e, vista, transporte } = armar(plan(camara()));
  await e.empezar(); await e.comenzar(); await reposo();
  await e.pausar();
  assert.equal(transporte.enPausa, true);
  transporte.hooks.onCamaraPerdida(); await reposo();
  assert.equal(e.vm.pausado, false);
  assert.equal(vista.errores.length, 1);
  assert.equal(transporte.cierresConexion, 1);
  assert.equal(transporte.enPausa, false);
  assert.equal(e.vm.sinCamara, true);
});

test("pausar un paso de tiempo no toca el envío de la cámara (no usa cámara)", async () => {
  const { e, transporte, poner } = armar(plan(tiempo()));
  await e.empezar(); poner(1000); await e.comenzar();
  await e.pausar(); await e.reanudar();
  assert.equal(transporte.pausasEnvio, 0);
  assert.equal(transporte.reanudaciones, 0);
});

test("el aviso de que se graba (o ya no) llega a la vista; una vista que no lo muestra no se rompe", async () => {
  const { e, transporte, vista } = armar(plan(camara()));
  await e.empezar();
  assert.doesNotThrow(() => transporte.hooks.onGrabando(true));                  // esta vista no tiene alGrabar: se ignora
  const avisos = [];
  vista.alGrabar = (activo) => avisos.push(activo);
  transporte.hooks.onGrabando(true);
  transporte.hooks.onGrabando(false);
  assert.deepEqual(avisos, [true, false]);
});

// Cada causa por la que el navegador no da la cámara se le dice a la persona en palabras simples (y siempre puede seguir con «Terminé»).
for (const [nombre, texto] of [["NotAllowedError", "permiso"], ["NotFoundError", "No encontramos una cámara"], ["NotReadableError", "Otra aplicación"],
                              ["TypeError", "Este navegador no puede usar la cámara"], ["AbortError", "Otra aplicación"]]) {
  test(`si la camara falla con ${nombre} se explica la causa y se puede seguir`, async () => {
    const error = Object.assign(new Error("x"), { name: nombre });
    const { e, vista, transporte } = armar(plan(camara({ series: 1 })), { camaraFalla: true, errorCamara: error });
    await e.empezar();
    await e.comenzar();
    await reposo();
    assert.equal(vista.errores.length, 1);
    assert.ok(vista.errores[0].includes(texto), vista.errores[0]);
    assert.ok(vista.errores[0].includes("«Terminé»"), vista.errores[0]);
    assert.equal(transporte.camarasCerradas, 1);                                  // lo que se hubiera abierto se suelta
    assert.equal(e.vm.fase, M.FASE.EJECUTANDO);
  });
}

test("un error raro de la camara cae en el aviso general", () => {
  assert.ok(Ejecutor.mensajeDeCamara(Object.assign(new Error("?"), { name: "Rarisimo" })).startsWith("No pudimos usar la cámara."));
});

test("si el servidor no responde o falla el motor, avisa en simple, suelta la camara y deja seguir como declarado", async () => {
  for (const hook of ["onSesionSinRespuesta", "onErrorSesion"]) {
    const { e, vista, transporte } = armar(plan(camara({ series: 1 })));
    await e.empezar();
    await e.comenzar();
    await reposo();
    transporte.hooks[hook]({ mensaje: "x" });
    await reposo();
    assert.ok(vista.errores.at(-1).startsWith("No pudimos conectar la cámara con el contador."), vista.errores.at(-1));
    assert.equal(transporte.camarasCerradas, 1);
    assert.equal(e.vm.fase, M.FASE.EJECUTANDO);
    assert.equal(e.vm.sinCamara, true);
  }
});

// ---- corte de internet a mitad de una serie con camara
test("si se corta internet en plena serie avisa, y al volver la conexion la cuenta empieza de cero (el servidor tambien)", async () => {
  const { e, vista, transporte } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onFrame({ count: 2, detectado: true });
  assert.equal(e.vm.conteo, 2);
  transporte.hooks.onDesconexion("transport close");
  assert.deepEqual(vista.cortes, ["cortada"]);
  transporte.hooks.onReconectado();
  await reposo();
  assert.equal(e.vm.conteo, 0);
  assert.deepEqual(vista.cortes, ["cortada", "vuelta"]);
  assert.equal(e.vm.fase, M.FASE.EJECUTANDO);
  assert.equal(vista.errores.length, 0);
});

test("si internet no vuelve en el plazo, la persona sigue sin camara en vez de mirar una cuenta congelada", async () => {
  const { e, vista, transporte } = armar(plan(camara({ series: 1 })), {});
  e.esperaCorteMs = 10;
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onDesconexion("transport close");
  await new Promise((r) => setTimeout(r, 40));
  assert.ok(vista.errores.at(-1).startsWith("Sigue sin haber internet"), vista.errores.at(-1));
  assert.equal(e.vm.sinCamara, true);
  assert.equal(transporte.cierresConexion, 1);
  assert.deepEqual(vista.cortes.at(-1), "");
});

test("un corte durante el descanso no abre una sesion fantasma: el payload es null sin serie abierta", async () => {
  const { e, transporte, poner } = armar(plan(camara({ series: 2 })));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onFrame({ count: 3 });
  await reposo();
  assert.equal(e.vm.fase, M.FASE.DESCANSANDO);
  assert.equal(transporte.payloadIniciar(), null);
  poner(60000);
  await e.tick();
  await reposo();
  assert.deepEqual(transporte.payloadIniciar().token, "tok-2");                  // ya con la serie 2 abierta
});

test("la cuenta de la maquina no se reinicia fuera de un ejercicio con camara", () => {
  const e = M.crear(plan(tiempo()));
  const r = M.transicion(M.transicion(e, { tipo: "empezar" }, 0).estado, { tipo: "reiniciar_conteo" }, 0);
  assert.equal(r.efectos.length, 0);
});

test("si el token de una serie sin camara fallo al empezar (sin internet), se pide de nuevo al terminar y se guarda", async () => {
  let fallar = true;
  const { e, vista, llamadas } = armar(plan(declarado()), {});
  const original = e.fetch;
  e.fetch = async (url, init) => (fallar && url.endsWith("/token") ? { ok: false, json: async () => ({}) } : original(url, init));
  await e.empezar();
  await e.comenzar();
  await reposo();
  fallar = false;                                                                // vuelve internet
  await e.termine();
  assert.equal(llamadas.filter((l) => l.url === "/mi/sesion/paso").length, 1);
  assert.equal(vista.terminada, 1);
});

// ---- la capsula cambio o la sesion se perdio a mitad del recorrido
function fetchConEstado(estado, extra = {}) {
  return async () => ({ ok: false, status: estado, redirected: false, json: async () => ({ mensaje: "x" }), ...extra });
}

for (const [nombre, respuesta, codigo] of [
  ["quitaron la capsula (409)", { status: 409 }, "capsula"],
  ["sacaron el ejercicio de la capsula (400 con mensaje)", { status: 400 }, "capsula"],
  ["la sesion se perdio y el servidor manda al ingreso (redireccion)", { status: 200, ok: true, redirected: true }, "sesion"],
  ["la sesion se perdio (401)", { status: 401 }, "sesion"],
  ["la sesion se perdio y falla el CSRF (400 sin mensaje)", { status: 400, json: async () => { throw new Error("html"); } }, "sesion"],
]) {
  test(`al empezar un ejercicio con camara: ${nombre} corta el recorrido y lo explica (${codigo})`, async () => {
    const { e, vista, transporte } = armar(plan(camara()));
    e.fetch = fetchConEstado(respuesta.status, respuesta);
    await e.empezar();
    await e.comenzar();
    await reposo();
    assert.deepEqual(vista.interrupciones, [codigo]);
    assert.equal(vista.detenida, 0);
    assert.equal(vista.errores.length, 0);                                       // no se disfraza de «problema de la camara»
    assert.equal(transporte.aperturas, 0);                                       // y ni siquiera se prende la camara
    assert.equal(e.vm.fase, M.FASE.DETENIDA);
  });
}

test("en un ejercicio declarado, si quitaron la capsula tambien se corta y no dice «pero puedes seguir»", async () => {
  const { e, vista } = armar(plan(declarado()));
  e.fetch = fetchConEstado(409);
  await e.empezar();
  await e.comenzar();
  await reposo();
  assert.deepEqual(vista.interrupciones, ["capsula"]);
  assert.equal(vista.errores.length, 0);
});

test("si la sesion se pierde al guardar un ejercicio declarado se avisa que se cerro la sesion", async () => {
  const { e, vista } = armar(plan(declarado(), declarado()));
  const original = e.fetch;
  e.fetch = async (url, init) => (url.endsWith("/paso") ? { ok: true, status: 200, redirected: true, json: async () => { throw new Error("html"); } } : original(url, init));
  await e.empezar();
  await e.comenzar();
  await reposo();
  await e.termine();
  await reposo();
  assert.deepEqual(vista.interrupciones, ["sesion"]);
  assert.equal(vista.errores.length, 0);
});

test("un fallo de red normal (sin codigo) sigue siendo «no pudimos guardar, pero puedes seguir»", async () => {
  const { e, vista } = armar(plan(declarado()), { fetchFalla: true });
  await e.empezar();
  await e.comenzar();
  await reposo();
  assert.deepEqual(vista.interrupciones, []);
  assert.equal(vista.errores.at(-1), "No pudimos guardar este ejercicio, pero puedes seguir.");
});

test("si el servidor rechaza la conexion por sesion vencida (connect_error «no autenticado») se corta con el aviso de sesion", async () => {
  const { e, vista, transporte } = armar(plan(camara()));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onErrorConexion(new Error("no autenticado"));
  await reposo();
  assert.deepEqual(vista.interrupciones, ["sesion"]);
  transporte.hooks.onErrorConexion(new Error("xhr poll error"));                  // sin red: no es una sesion perdida
  assert.deepEqual(vista.interrupciones, ["sesion"]);
});

test("si la camara se desconecta a mitad de la serie se dice que se desconecto y se sigue sin camara", async () => {
  const { e, vista, transporte } = armar(plan(camara({ series: 1 })));
  await e.empezar();
  await e.comenzar();
  await reposo();
  transporte.hooks.onCamaraPerdida();
  await reposo();
  assert.ok(vista.errores.at(-1).startsWith("Se desconectó la cámara."), vista.errores.at(-1));
  assert.equal(transporte.camarasCerradas, 1);
  assert.equal(e.vm.sinCamara, true);
});

// ---- (capa 8, 13-1) la serie dice de que ejercicio es
test("el pedido del token lleva el id del ejercicio que la persona esta viendo, no solo su posicion", async () => {
  const { e, llamadas } = armar(plan(declarado({ id_item: 41 }), tiempo({ id_item: 52 })));
  await e.empezar();
  await e.comenzar();
  await e.termine();
  await e.comenzar();
  assert.deepEqual(llamadas.filter((l) => l.url.endsWith("/token")).map((l) => l.cuerpo.id_item), [41, 52]);
});

// ---- (capa 8, 13-2) el final solo cuenta lo que el servidor confirmo
function red(e) {
  const original = e.fetch;
  const estado = { cortada: false, pasos: [] };
  e.fetch = async (url, init) => {
    if (estado.cortada) throw new TypeError("Failed to fetch");
    if (url.endsWith("/paso")) estado.pasos.push(JSON.parse(init.body).token);
    return original(url, init);
  };
  return estado;
}

async function hacer(e) { await e.comenzar(); await reposo(); await e.termine(); await reposo(); }

test("una serie que no se pudo guardar se reintenta sola en la siguiente y al final todo cuenta", async () => {
  const { e, vista } = armar(plan(declarado(), declarado()));
  const r = red(e);
  await e.empezar();
  await e.comenzar();
  await reposo();
  r.cortada = true;
  await e.termine();
  assert.equal(e.vm.ejerciciosCompletos, 0);
  assert.equal(e.vm.sinGuardar, 1);
  r.cortada = false;
  await hacer(e);
  assert.equal(r.pasos.length, 2);
  assert.equal(new Set(r.pasos).size, 2);
  assert.deepEqual([e.vm.ejerciciosCompletos, e.vm.sinGuardar, e.vm.guardando], [2, 0, false]);
  assert.equal(vista.errores.at(-1), "");                                         // el aviso de «no pudimos guardar» ya no vale
});

test("sin internet hasta el final: no dice que hizo ejercicios que no se guardaron y se puede intentar otra vez", async () => {
  const { e, vista } = armar(plan(declarado(), declarado()));
  const r = red(e);
  await e.empezar();
  await hacer(e);
  await e.comenzar();
  await reposo();
  r.cortada = true;
  await e.termine();
  assert.equal(vista.terminada, 1);
  assert.deepEqual([e.vm.ejerciciosCompletos, e.vm.sinGuardar, e.vm.porReintentar], [1, 1, 1]);
  await e.reintentarGuardar();                                                    // sigue sin red
  assert.equal(e.vm.sinGuardar, 1);
  r.cortada = false;
  await e.reintentarGuardar();
  assert.deepEqual([e.vm.ejerciciosCompletos, e.vm.sinGuardar], [2, 0]);
  assert.equal(vista.renders.at(-1).sinGuardar, 0);
});

test("mientras se guarda la ultima serie la pantalla final dice que esta guardando", async () => {
  const { e, vista } = armar(plan(declarado()));
  await e.empezar();
  await hacer(e);
  const final = vista.renders.filter((v) => v.fase === M.FASE.TERMINADA);
  assert.equal(final[0].guardando, true);
  assert.equal(e.vm.guardando, false);
});

test("al detener con series sin guardar tambien se reintenta y se dice cuantas faltan", async () => {
  const { e, vista } = armar(plan(declarado(), declarado()));
  const r = red(e);
  await e.empezar();
  await e.comenzar();
  await reposo();
  r.cortada = true;
  await e.termine();
  await e.detener();
  assert.equal(vista.detenida, 1);
  assert.equal(e.vm.sinGuardar, 1);
  r.cortada = false;
  await e.reintentarGuardar();
  assert.equal(e.vm.sinGuardar, 0);
});

test("si el contador no confirma la serie de camara no se cuenta ni se ofrece reintentar lo que no se puede", async () => {
  for (const respuesta of [{ error: new Error("sin_conexion"), respuesta: null }, { error: null, respuesta: { guardado: false } }]) {
    const { e, transporte } = armar(plan(camara({ series: 1 })));
    transporte.finalizarSesion = async () => respuesta;
    await e.empezar();
    await e.comenzar();
    await reposo();
    transporte.hooks.onFrame({ count: 3 });
    await reposo();
    await reposo();
    assert.deepEqual([e.vm.ejerciciosCompletos, e.vm.sinGuardar, e.vm.porReintentar], [0, 1, 0]);
  }
});

test("un paso de tiempo sin red al empezar pide el token al reintentar y espera a que el servidor lo acepte", async () => {
  const { e, poner } = armar(plan(tiempo()));
  let red_ = false, corto = true, tokens = 0;
  e.fetch = async (url) => {
    if (!red_) throw new TypeError("Failed to fetch");
    if (url.endsWith("/token")) { tokens++; return { ok: true, status: 200, json: async () => ({ token: "t" }) }; }
    if (corto) return { ok: false, status: 400, json: async () => ({ mensaje: "x", codigo: "muy_corto" }) };
    return { ok: true, status: 200, json: async () => ({ guardado: true }) };
  };
  await e.empezar();
  await e.comenzar();
  await reposo();
  poner(10000);
  await e.tick();
  assert.equal(e.vm.porReintentar, 1);
  red_ = true;
  await e.reintentarGuardar();
  assert.equal(e.vm.porReintentar, 1);                                            // aun no pasa el tiempo para el servidor
  corto = false;
  await e.reintentarGuardar();
  assert.deepEqual([e.vm.sinGuardar, tokens], [0, 1]);                            // con el mismo token
});
