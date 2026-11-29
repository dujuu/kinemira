// Pruebas del grabador de video del navegador (app/static/js/nucleo/grabador.js) con un MediaRecorder, un reloj y un temporizador falsos.
// Se ejecutan con `node --test tests/js` (sin dependencias: usa el ejecutor de pruebas que trae Node).
const test = require("node:test");
const assert = require("node:assert/strict");
const Grabador = require("../../app/static/js/nucleo/grabador.js");

const { crearGrabador, subirGrabacion, paraTransporte } = Grabador;

// El MediaRecorder de verdad avisa «dataavailable» y «stop» de forma asíncrona tras stop(); el falso hace lo mismo.
function falsoMediaRecorder({ soportados = ["video/webm;codecs=vp8", "video/webm", "video/mp4"], bytes = 500, falla = {} } = {}) {
  const creados = [];
  class MediaRecorderFalso {
    static isTypeSupported(mime) { return soportados.includes(mime); }
    constructor(stream, opciones) {
      if (falla.alCrear) throw new Error("no se puede crear");
      this.stream = stream; this.opciones = opciones; this.state = "inactive"; this.llamadas = [];
      creados.push(this);
    }
    start(intervalo) { if (falla.start) throw new Error("no arranca"); this.state = "recording"; this.intervalo = intervalo; this.llamadas.push("start"); }
    pause() { this.state = "paused"; this.llamadas.push("pause"); }
    resume() { this.state = "recording"; this.llamadas.push("resume"); }
    stop() {
      if (this.state === "inactive") throw new Error("InvalidStateError");
      this.state = "inactive"; this.llamadas.push("stop");
      if (falla.sinStop) return;                                       // el navegador nunca avisa que terminó
      setImmediate(() => {
        if (bytes && this.ondataavailable) this.ondataavailable({ data: new Blob([new Uint8Array(bytes)]) });
        if (this.onstop) this.onstop();
      });
    }
    entregar(n) { this.ondataavailable({ data: new Blob([new Uint8Array(n)]) }); }
  }
  return { MediaRecorderFalso, creados };
}

function armar(opciones = {}, mr = {}) {
  const { MediaRecorderFalso, creados } = falsoMediaRecorder(mr);
  let ms = 0;
  const temporizadores = [];
  const temporizador = {
    poner(f, espera) { temporizadores.push({ f, espera, activo: true }); return temporizadores.length - 1; },
    quitar(id) { if (temporizadores[id]) temporizadores[id].activo = false; },
  };
  const avisos = [];
  const g = crearGrabador({
    MediaRecorder: MediaRecorderFalso, ahora: () => ms, temporizador, consola: { warn: (...a) => avisos.push(a.join(" ")) }, ...opciones,
  });
  return { g, creados, temporizadores, avisos, hora: (t) => { ms = t; }, activos: () => temporizadores.filter((t) => t.activo) };
}

const FLUJO = { id: "flujo-falso" };

test("test_elige_el_primer_mime_soportado: usa el primero de la lista que el navegador sabe grabar", () => {
  const a = armar({}, { soportados: ["video/webm", "video/mp4"] });          // el navegador no tiene vp8 a secas: sigue con el siguiente
  assert.equal(a.g.iniciar(FLUJO), true);
  assert.equal(a.creados[0].opciones.mimeType, "video/webm");
  assert.equal(a.creados[0].stream, FLUJO);
  assert.equal(a.creados[0].opciones.videoBitsPerSecond, 600000);
  assert.equal(a.creados[0].intervalo, 1000);                              // pide trozos cada segundo: lo grabado no se pierde en un solo bloque

  const b = armar({ mimes: ["video/mp4", "video/webm"] });                    // el orden que se pide manda
  b.g.iniciar(FLUJO);
  assert.equal(b.creados[0].opciones.mimeType, "video/mp4");

  const c = armar({}, { soportados: ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"] });
  c.g.iniciar(FLUJO);
  assert.equal(c.creados[0].opciones.mimeType, "video/webm;codecs=vp8");     // vp9 no está en la lista: pesa más de codificar

  const d = armar({}, { soportados: ["video/mp4"] });                         // Safari
  d.g.iniciar(FLUJO);
  assert.equal(d.creados[0].opciones.mimeType, "video/mp4");
});

test("test_sin_soporte_no_graba_y_no_lanza: sin MediaRecorder, sin tipo soportado o con un error no pasa nada", async () => {
  const casos = {
    "sin MediaRecorder": armar({ MediaRecorder: null }),
    "Safari viejo sin isTypeSupported": armar({ MediaRecorder: class { constructor() { throw new Error("no debería crearse"); } } }),
    "ningún tipo soportado": armar({}, { soportados: ["video/ogg"] }),
    "el constructor lanza": armar({}, { falla: { alCrear: true } }),
    "start lanza": armar({}, { falla: { start: true } }),
  };
  for (const [nombre, { g }] of Object.entries(casos)) {
    assert.equal(g.iniciar(FLUJO), false, nombre);
    assert.equal(g.activo, false, nombre);
    assert.doesNotThrow(() => { g.pausar(); g.reanudar(); }, nombre);
    assert.equal(await g.detener(), null, nombre);
  }
  const sinFlujo = armar();
  assert.equal(sinFlujo.g.iniciar(null), false);                              // la cámara aún no está abierta
  assert.equal(sinFlujo.creados.length, 0);
});

test("lo que sale mal se deja en la consola (nada llega a la pantalla)", () => {
  const { g, avisos } = armar({}, { falla: { alCrear: true } });
  g.iniciar(FLUJO);
  assert.equal(avisos.length, 1);
  assert.match(avisos[0], /grabaci/i);
});

test("test_pausar_y_reanudar_no_graban_la_pausa: el tiempo en pausa no cuenta y el grabador se detiene de verdad", async () => {
  const { g, creados, hora } = armar();
  hora(1000);
  g.iniciar(FLUJO);
  hora(11000);                                                                // 10 s grabando
  g.pausar();
  assert.equal(creados[0].state, "paused");
  assert.equal(g.activo, true);                                               // en pausa sigue siendo una grabación en curso
  hora(71000);                                                                // 60 s mirando el ejemplo
  g.pausar();                                                                 // pausar dos veces no cuenta dos veces
  g.reanudar();
  assert.equal(creados[0].state, "recording");
  hora(76000);                                                                // 5 s más
  const r = await g.detener();
  assert.equal(r.duracion, 15);                                               // 10 + 5, no 75
  assert.deepEqual(creados[0].llamadas, ["start", "pause", "resume", "stop"]);
});

test("pausar sin haber iniciado, reanudar sin pausa y detener dos veces son inocuos", async () => {
  const { g, creados, hora } = armar();
  g.pausar(); g.reanudar();
  assert.equal(creados.length, 0);
  g.iniciar(FLUJO);
  g.reanudar();                                                               // no estaba en pausa
  hora(3000);
  assert.deepEqual(creados[0].llamadas, ["start"]);
  assert.ok(await g.detener());
  assert.equal(await g.detener(), null);                                      // lo entregado una vez no se entrega otra: no se sube dos veces
  assert.equal(g.iniciar(FLUJO), false);                                      // un grabador es de una sola grabación
});

test("test_detener_devuelve_un_blob_con_la_duracion: junta los trozos y dice cuánto duró", async () => {
  const { g, creados, hora } = armar();
  hora(0);
  g.iniciar(FLUJO);
  creados[0].entregar(300);
  creados[0].entregar(200);
  hora(42400);
  const promesa = g.detener();
  assert.equal(g.activo, false);                                              // ya no graba aunque el navegador aún no avise
  const r = await promesa;
  assert.equal(r.mime, "video/webm;codecs=vp8");
  assert.equal(r.blob.type, "video/webm;codecs=vp8");
  assert.equal(r.blob.size, 300 + 200 + 500);                                 // los dos trozos + el último que entrega stop()
  assert.equal(r.duracion, 42.4);
});

test("una grabación sin nada dentro no se entrega", async () => {
  const { g, hora } = armar({}, { bytes: 0 });
  g.iniciar(FLUJO);
  hora(5000);
  assert.equal(await g.detener(), null);
});

test("si el navegador nunca avisa que terminó, detener no se queda esperando para siempre", async () => {
  const { g, creados, temporizadores, hora } = armar({}, { falla: { sinStop: true } });
  g.iniciar(FLUJO);
  creados[0].entregar(400);
  hora(8000);
  const promesa = g.detener();
  const guardia = temporizadores.filter((t) => t.activo).at(-1);              // la guardia de cierre
  assert.ok(guardia && guardia.espera >= 1000);
  guardia.f();
  const r = await promesa;
  assert.equal(r.blob.size, 400);                                             // lo que ya había llegado no se pierde
  assert.equal(r.duracion, 8);
});

test("si la cámara se corta, el navegador cierra la grabación solo y lo grabado hasta ahí se entrega", async () => {
  const { g, creados, hora } = armar();
  hora(0);
  g.iniciar(FLUJO);
  creados[0].entregar(700);
  hora(6000);
  creados[0].state = "inactive";
  creados[0].onstop();                                                        // «stop» sin que nadie lo pidiera
  assert.equal(g.activo, false);
  const r = await g.detener();
  assert.equal(r.blob.size, 700);
  assert.equal(r.duracion, 6);
});

test("test_se_corta_al_llegar_al_maximo: a los segundos pedidos se detiene sola y guarda lo grabado", async () => {
  const { g, creados, activos, hora } = armar({ maxSegundos: 5 });
  hora(0);
  g.iniciar(FLUJO);
  const corte = activos()[0];
  assert.equal(corte.espera, 5000);
  hora(5000);
  corte.f();                                                                  // se cumple el máximo
  assert.equal(creados[0].state, "inactive");
  assert.equal(g.activo, false);
  hora(60000);                                                                // pasa más tiempo antes de que alguien llame a detener()
  const r = await g.detener();
  assert.equal(r.duracion, 5);
});

test("el máximo cuenta solo lo grabado: la pausa lo congela y al seguir queda lo que faltaba", () => {
  const { g, activos, temporizadores, hora } = armar({ maxSegundos: 10 });
  hora(0);
  g.iniciar(FLUJO);
  hora(4000);
  g.pausar();
  assert.equal(activos().length, 0);                                          // en pausa el reloj del máximo no corre
  hora(50000);
  g.reanudar();
  const corte = temporizadores.filter((t) => t.activo)[0];
  assert.equal(corte.espera, 6000);                                           // 10 s - 4 s ya grabados
});

test("al llegar al máximo avisa una sola vez que dejó de grabar (alCortar), con el grabador ya inactivo; detener no lo avisa", async () => {
  const avisos = [];
  let estabaActivo = null;
  const cortado = armar({ maxSegundos: 5, alCortar: () => { avisos.push("corte"); estabaActivo = cortado.g.activo; } });
  cortado.hora(0);
  cortado.g.iniciar(FLUJO);
  cortado.hora(5000);
  cortado.activos()[0].f();
  assert.deepEqual(avisos, ["corte"]);
  assert.equal(estabaActivo, false);                                          // ya no graba cuando la pantalla se entera
  assert.ok(await cortado.g.detener());                                       // lo grabado hasta ahí se entrega igual
  assert.deepEqual(avisos, ["corte"]);

  const detenido = armar({ maxSegundos: 5, alCortar: () => avisos.push("otro corte") });
  detenido.g.iniciar(FLUJO);
  await detenido.g.detener();                                                 // terminar por voluntad propia no es un corte
  assert.deepEqual(avisos, ["corte"]);
});

test("un aviso de corte que falla no rompe el cierre ni se muestra: queda en la consola", async () => {
  const { g, activos, avisos, hora } = armar({ maxSegundos: 5, alCortar: () => { throw new Error("la pantalla falló"); } });
  hora(0);
  g.iniciar(FLUJO);
  hora(5000);
  assert.doesNotThrow(() => activos()[0].f());
  assert.match(avisos.join("\n"), /falló el aviso del corte/);
  assert.equal((await g.detener()).duracion, 5);
});

test("detener libera el temporizador del máximo", async () => {
  const { g, activos } = armar({ maxSegundos: 10 });
  g.iniciar(FLUJO);
  assert.equal(activos().length, 1);
  await g.detener();
  assert.equal(activos().length, 0);
});

// ------------------------------------------------------------------------------------------------ subir
const FORMULARIO = class { constructor() { this.campos = []; } append(k, v, nombre) { this.campos.push([k, v, nombre]); } };

function subida(respuesta, extra = {}) {
  const llamadas = [];
  const fetch = async (url, init) => {
    llamadas.push({ url, init });
    if (respuesta instanceof Error) throw respuesta;
    return respuesta;
  };
  const args = { fetch, ticket: "tk-1", csrf: "csrf-1", blob: new Blob([new Uint8Array(10)], { type: "video/webm" }), mime: "video/webm",
                 duracion: 12.3, FormData: FORMULARIO, consola: { warn() {} }, ...extra };
  return { args, llamadas };
}

test("subir manda el ticket, el video y la duración con el token CSRF y devuelve true si el servidor lo acepta", async () => {
  const { args, llamadas } = subida({ ok: true, status: 200 });
  assert.equal(await subirGrabacion(args), true);
  const [{ url, init }] = llamadas;
  assert.equal(url, "/grabaciones/subir");
  assert.equal(init.method, "POST");
  assert.equal(init.headers["X-CSRFToken"], "csrf-1");
  assert.equal(init.credentials, "same-origin");
  const campos = Object.fromEntries(init.body.campos.map(([k, v]) => [k, v]));
  assert.equal(campos.ticket, "tk-1");
  assert.equal(campos.duracion, "12.3");
  assert.equal(campos.video.size, 10);
  assert.equal(campos.video.type, "video/webm");
  assert.match(init.body.campos.find(([k]) => k === "video")[2], /\.webm$/);
  assert.equal(init.headers["Content-Type"], undefined);                      // lo pone el navegador, con el borde del multipart
});

test("subir acepta que el servidor ya la tuviera (204) y usa la dirección que se le dé", async () => {
  const { args, llamadas } = subida({ ok: true, status: 204 }, { url: "/otra/subir", mime: "video/mp4", blob: new Blob([new Uint8Array(4)], { type: "" }) });
  assert.equal(await subirGrabacion(args), true);
  assert.equal(llamadas[0].url, "/otra/subir");
  const video = llamadas[0].init.body.campos.find(([k]) => k === "video");
  assert.equal(video[1].type, "video/mp4");                                   // el tipo del archivo sale del mime aunque el blob no lo trajera
  assert.match(video[2], /\.mp4$/);
});

test("test_subir_devuelve_false_si_falla_la_red: sin conexión, con error del servidor o con datos que faltan, sin lanzar", async () => {
  assert.equal(await subirGrabacion(subida(new Error("sin red")).args), false);
  assert.equal(await subirGrabacion(subida({ ok: false, status: 503 }).args), false);
  assert.equal(await subirGrabacion(subida({ ok: false, status: 413 }).args), false);
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200 }, { ticket: null }).args), false);
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200 }, { blob: null }).args), false);
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200 }, { blob: new Blob([]) }).args), false);   // un archivo vacío no se sube
});

test("test_subir_devuelve_false_si_la_sesion_caduco: el 302 al login no es «subido» (no se sigue el redirect y se descarta el que se siguió)", async () => {
  const { args, llamadas } = subida({ ok: false, status: 0, type: "opaqueredirect", redirected: false });
  assert.equal(await subirGrabacion(args), false);
  assert.equal(llamadas[0].init.redirect, "manual");                          // no se sigue al login: ahí contestaría un 200 con otra página
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200, type: "basic", redirected: true }).args), false);      // un navegador que sí lo siguió
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200, type: "opaqueredirect" }).args), false);
  assert.equal(await subirGrabacion(subida({ ok: true, status: 200, type: "basic", redirected: false }).args), true);      // lo normal sigue siendo true
  assert.equal(await subirGrabacion(subida({ ok: true, status: 204, type: "basic", redirected: false }).args), true);
});

test("paraTransporte entrega el aviso de corte al grabador de cada serie", async () => {
  const { MediaRecorderFalso } = falsoMediaRecorder();
  let cortes = 0;
  const t = paraTransporte({ csrf: "x", MediaRecorder: MediaRecorderFalso, fetch: async () => ({ ok: true }), FormData: FORMULARIO,
                             temporizador: { poner: (f) => { t.dispararMaximo = f; return 1; }, quitar() {} } });
  const g = t.crear(60, () => { cortes += 1; });
  g.iniciar(FLUJO);
  t.dispararMaximo();
  assert.equal(cortes, 1);
  assert.ok(await g.detener());
});

// ------------------------------------------------------------------------------------------ transporte
test("paraTransporte arma el grabador y la subida que usa el transporte, con el MediaRecorder y el token de la pantalla", async () => {
  const { MediaRecorderFalso, creados } = falsoMediaRecorder();
  const llamadas = [];
  const fetch = async (url, init) => { llamadas.push([url, init]); return { ok: true, status: 200 }; };
  const t = paraTransporte({ csrf: "csrf-9", url: "/grabaciones/subir", MediaRecorder: MediaRecorderFalso, fetch, FormData: FORMULARIO });
  const g = t.crear(120);
  assert.equal(g.iniciar(FLUJO), true);
  assert.equal(creados.length, 1);
  assert.equal(await t.subir({ ticket: "tk-2", blob: new Blob([new Uint8Array(3)]), mime: "video/webm", duracion: 4 }), true);
  assert.equal(llamadas[0][1].headers["X-CSRFToken"], "csrf-9");
  assert.ok(await g.detener());                                               // con el temporizador de verdad: hay que soltarlo
});

test("paraTransporte sin MediaRecorder en el navegador entrega un grabador que no graba", async () => {
  const t = paraTransporte({ csrf: "x", MediaRecorder: null });
  const g = t.crear(60);
  assert.equal(g.iniciar(FLUJO), false);
  assert.equal(await g.detener(), null);
});
