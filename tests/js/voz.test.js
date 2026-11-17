// Pruebas de la cola de voz (app/static/js/nucleo/voz.js): sin navegador, con un sintetizador falso y reloj simulado.
const test = require("node:test");
const assert = require("node:assert/strict");
const { Voz } = require("../../app/static/js/nucleo/voz.js");

class Frase { constructor(texto) { this.text = texto; } }

function sintetizadorFalso(voces = []) {
  const s = {
    dichas: [], hablando: null, cancelaciones: 0,
    speak(frase) { s.hablando = frase; s.dichas.push(frase.text); },
    cancel() { s.cancelaciones += 1; s.hablando = null; },
    getVoices: () => voces,
    termina() { const f = s.hablando; s.hablando = null; if (f && f.onend) f.onend(); },
  };
  return s;
}
function crear(extra = {}) {
  const reloj = { t: 0 };
  const sintetizador = extra.sintetizador || sintetizadorFalso();
  const tareas = [];
  const voz = new Voz({ sintetizador, Frase, ahora: () => reloj.t, temporizador: { poner: (f) => tareas.push(f) && tareas.length, quitar: () => {} }, ...extra });
  return { voz, sintetizador, reloj, tareas };
}

test("dice un mensaje y, al terminar, el siguiente: nunca dos a la vez", () => {
  const { voz, sintetizador } = crear();
  voz.decir("uno", { clase: "CONTEO" });
  voz.decir("Muy bien", { clase: "REFUERZO" });
  assert.deepEqual(sintetizador.dichas, ["uno"]);
  sintetizador.termina();
  assert.deepEqual(sintetizador.dichas, ["uno", "Muy bien"]);
});

test("el numero de la repeticion corta lo que se esta diciendo", () => {
  const { voz, sintetizador } = crear();
  voz.decir("Mantén la espalda más derecha", { clase: "CORRECCION" });
  voz.decir("3", { clase: "CONTEO" });
  assert.equal(sintetizador.cancelaciones, 1);
  assert.deepEqual(sintetizador.dichas, ["Mantén la espalda más derecha", "3"]);
});

test("una correccion no corta a otra frase en curso; espera su turno y gana a lo menos importante", () => {
  const { voz, sintetizador } = crear();
  voz.decir("Baja", { clase: "DIRECCION" });
  voz.decir("¡Excelente!", { clase: "REFUERZO" });
  voz.decir("Más despacio", { clase: "CORRECCION" });
  assert.equal(sintetizador.cancelaciones, 0);
  sintetizador.termina();
  assert.equal(sintetizador.dichas[1], "Más despacio");        // pasó delante del refuerzo
  sintetizador.termina();
  assert.equal(sintetizador.dichas[2], "¡Excelente!");
});

test("un mensaje nuevo de la misma clase reemplaza al que aun no se dijo", () => {
  const { voz, sintetizador } = crear();
  voz.decir("1", { clase: "CONTEO" });
  voz.decir("Sube", { clase: "DIRECCION" });
  voz.decir("Baja", { clase: "DIRECCION" });
  assert.equal(voz.pendientes, 1);
  sintetizador.termina();
  assert.deepEqual(sintetizador.dichas, ["1", "Baja"]);
});

test("lo que llega tarde se descarta en vez de acumularse", () => {
  const { voz, sintetizador, reloj } = crear();
  voz.decir("1", { clase: "CONTEO" });
  voz.decir("Sube", { clase: "DIRECCION" });
  reloj.t = 5000;                                              // la direccion caduco a los 1,2 s
  sintetizador.termina();
  assert.deepEqual(sintetizador.dichas, ["1"]);
  assert.equal(voz.pendientes, 0);
});

test("la cola es corta: si se llena, se pierde lo menos importante", () => {
  const { voz } = crear();
  voz.decir("a", { clase: "CONTEO" });
  voz.decir("b", { clase: "CORRECCION" });
  voz.decir("c", { clase: "REFUERZO" });
  voz.decir("d", { clase: "DIRECCION" });
  assert.ok(voz.pendientes <= 3);
});

test("apagar la voz calla de inmediato y no vuelve a hablar hasta encenderla", () => {
  const { voz, sintetizador } = crear();
  voz.decir("uno", { clase: "CONTEO" });
  voz.activar(false);
  assert.equal(sintetizador.cancelaciones, 1);
  assert.equal(voz.decir("dos", { clase: "CONTEO" }), false);
  voz.activar(true);
  assert.equal(voz.decir("tres", { clase: "CONTEO" }), true);
  assert.equal(sintetizador.dichas.at(-1), "tres");
});

test("el aviso tardio de una frase cortada no hace hablar a la siguiente antes de tiempo", () => {
  const { voz, sintetizador } = crear();
  voz.decir("larga", { clase: "CORRECCION" });
  const cortada = sintetizador.hablando;
  voz.decir("2", { clase: "CONTEO" });
  cortada.onend();                                             // el navegador avisa tarde que la primera terminó
  assert.deepEqual(sintetizador.dichas, ["larga", "2"]);       // "2" sigue en curso, no se saltó nada
  assert.equal(voz.hablando, true);
});

test("si el navegador nunca avisa que termino, la guardia destraba la cola", () => {
  const { voz, sintetizador, tareas } = crear();
  voz.decir("uno", { clase: "CONTEO" });
  voz.decir("Muy bien", { clase: "REFUERZO" });
  tareas[0]();                                                 // vence la guardia
  assert.deepEqual(sintetizador.dichas, ["uno", "Muy bien"]);
});

test("elige la voz en espanol de Chile y, si no, una latinoamericana, y la velocidad es la lenta", () => {
  const voces = [{ lang: "en-US", name: "en" }, { lang: "es-ES", name: "es" }, { lang: "es_MX", name: "mx" }, { lang: "es-CL", name: "cl" }];
  const { voz, sintetizador } = crear({ sintetizador: sintetizadorFalso(voces) });
  voz.decir("hola", { clase: "CONTEO" });
  assert.equal(sintetizador.hablando.voice.name, "cl");
  assert.equal(sintetizador.hablando.rate, 0.9);
  const b = crear({ sintetizador: sintetizadorFalso([{ lang: "es-ES", name: "es" }, { lang: "es_MX", name: "mx" }]) });
  b.voz.decir("hola", { clase: "CONTEO" });
  assert.equal(b.sintetizador.hablando.voice.name, "mx");
});

test("sin soporte de voz no hace nada ni falla", () => {
  const voz = new Voz({ sintetizador: null, Frase: null });
  assert.equal(voz.soportada, false);
  assert.equal(voz.decir("hola", { clase: "CONTEO" }), false);
  voz.desbloquear(); voz.detener(); voz.activar(false);
});

test("una clase desconocida es un error de programacion, no un silencio", () => {
  const { voz } = crear();
  assert.throws(() => voz.decir("x", { clase: "OTRA" }));
});

test("desbloquear dice una frase vacia (habilita la voz tras el primer toque)", () => {
  const { voz, sintetizador } = crear();
  voz.desbloquear();
  assert.deepEqual(sintetizador.dichas, [""]);
});

// ------------------------------------------------------------------------------------------------ perfil sensorial
test("la LECTURA (el ejercicio entero para quien no ve) cede ante todo lo demás y no caduca esperando su turno", () => {
  const { voz, sintetizador, reloj } = crear();
  voz.decir("ocupada", { clase: "REFUERZO" });                 // algo se está diciendo
  voz.decir("Así se hace: sube y baja.", { clase: "LECTURA" });
  voz.decir("Baja más.", { clase: "CORRECCION" });
  reloj.t = 60000;                                              // mucho después: lo corriente ya caducó, la lectura no
  sintetizador.termina();
  assert.deepEqual(sintetizador.dichas, ["ocupada", "Así se hace: sube y baja."]);
});

test("el ENCUADRE va antes de la dirección y después del refuerzo, y caduca a los cuatro segundos", () => {
  const { voz, sintetizador, reloj } = crear();
  voz.decir("ocupada", { clase: "CONTEO" });
  voz.decir("Sube.", { clase: "DIRECCION" });
  voz.decir("Da un paso hacia atrás.", { clase: "ENCUADRE" });
  sintetizador.termina();
  assert.equal(sintetizador.dichas[1], "Da un paso hacia atrás.");
  voz.decir("Muévete un poco hacia tu izquierda.", { clase: "ENCUADRE" });
  reloj.t = 4001;
  sintetizador.termina();                                      // la dirección esperaba desde t=0 y caducó (1,2 s); el encuadre nuevo también (4 s)
  assert.equal(sintetizador.dichas.length, 2);
});

test("la velocidad de la voz se puede bajar para quien oye con dificultad", () => {
  const dichas = [];
  class FraseConVelocidad { constructor(t) { this.text = t; } }
  const sint = { speak: (f) => dichas.push(f.rate), cancel() {}, getVoices: () => [] };
  new Voz({ sintetizador: sint, Frase: FraseConVelocidad, velocidad: 0.75 }).decir("hola", { clase: "REFUERZO" });
  new Voz({ sintetizador: sint, Frase: FraseConVelocidad }).decir("hola", { clase: "REFUERZO" });
  assert.deepEqual(dichas, [0.75, 0.9]);
});

test("si el navegador se niega a hablar por falta de un gesto previo, lo dice, y tras desbloquear deja de decirlo", () => {
  const { voz, sintetizador } = crear();
  assert.equal(voz.bloqueada, false);
  voz.decir("hola", { clase: "REFUERZO" });
  sintetizador.hablando.onerror({ error: "not-allowed" });
  assert.equal(voz.bloqueada, true);
  voz.desbloquear();
  assert.equal(voz.bloqueada, false);
  voz.decir("otra", { clase: "REFUERZO" });
  sintetizador.hablando.onerror({ error: "interrupted" });     // cualquier otro error no es un bloqueo
  assert.equal(voz.bloqueada, false);
});
