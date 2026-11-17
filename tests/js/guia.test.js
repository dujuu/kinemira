// Pruebas de la guia (app/static/js/guia/guia.js): une interprete + frases + voz + pantalla con dobles de prueba.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const Guia = require("../../app/static/js/guia/guia.js");
const { Voz } = require("../../app/static/js/nucleo/voz.js");

const frases = JSON.parse(fs.readFileSync(path.join(__dirname, "../../app/static/datos/frases_guia.json"), "utf8"));
const cuadro = (extra = {}) => ({ detectado: true, estado_sesion: "contando", count: 0, direccion_sugerida: null, movimiento_brusco: false,
  alerta_asimetria: false, repeticion_incompleta: false, errores_forma: [], ...extra });

function montar(activa = true) {
  const dichas = []; const pantalla = { correccion: "(nada)", refuerzos: [] };
  const sintetizador = { speak: (f) => { dichas.push(f.text); setTimeout(() => f.onend && f.onend(), 0); }, cancel() {}, getVoices: () => [] };
  const reloj = { t: 0 };
  const voz = new Voz({ sintetizador, Frase: class { constructor(t) { this.text = t; } }, activa, ahora: () => reloj.t, temporizador: { poner: () => 1, quitar() {} } });
  const guia = new Guia({ frases, voz, ahora: () => reloj.t, vista: {
    mostrarCorreccion: (t) => { pantalla.correccion = t; }, mostrarRefuerzo: (t) => pantalla.refuerzos.push(t) } });
  const avanzar = (ms, datos) => { for (let i = 0; i < ms / 50; i++) { reloj.t += 50; guia.alCuadro(typeof datos === "function" ? datos(reloj.t) : datos); } };
  return { guia, dichas, pantalla, avanzar, reloj, voz };
}
const esperar = () => new Promise((r) => setTimeout(r, 5));

test("dice el numero de la repeticion", () => {
  const { avanzar, dichas } = montar();
  avanzar(100, cuadro({ count: 1 }));
  assert.deepEqual(dichas, ["1"]);
});

test("cada frase sale del archivo de frases (no hay texto escrito en el codigo)", () => {
  const { avanzar, dichas, pantalla } = montar();
  avanzar(1500, cuadro({ errores_forma: [{ nombre: "inclinacion_tronco", alerta: true }] }));
  assert.equal(pantalla.correccion, frases.correcciones.tronco);
  assert.ok(dichas.includes(frases.correcciones.tronco));
});

test("la correccion queda en pantalla aunque la voz este apagada o no exista", () => {
  const { avanzar, dichas, pantalla } = montar(false);
  avanzar(1500, cuadro({ movimiento_brusco: true }));
  assert.equal(pantalla.correccion, frases.correcciones.brusco);
  assert.deepEqual(dichas, []);
});

test("felicita con frases distintas, solo a repeticiones buenas", () => {
  const { guia, pantalla, reloj } = montar();
  for (let n = 1; n <= 6; n++) { reloj.t += 1000; guia.alCuadro(cuadro({ count: n })); }
  assert.deepEqual(pantalla.refuerzos, [frases.refuerzo[0], frases.refuerzo[1]]);
});

test("el logro que dice el servidor se muestra y se dice", () => {
  const { guia, pantalla, dichas } = montar();
  guia.alLogro(frases.logro.mas);
  assert.deepEqual(pantalla.refuerzos, [frases.logro.mas]);
  assert.deepEqual(dichas, [frases.logro.mas]);
  guia.alLogro(null);                                    // sin logro: no pasa nada
  assert.equal(pantalla.refuerzos.length, 1);
});

test("al cerrar se calla y borra la correccion; al reiniciar una serie vuelve a contar desde cero", async () => {
  const { guia, avanzar, pantalla, dichas } = montar();
  avanzar(1500, cuadro({ movimiento_brusco: true, count: 4 }));
  guia.alCerrar();
  assert.equal(pantalla.correccion, null);
  guia.reiniciar();
  await esperar();
  avanzar(100, cuadro({ count: 1 }));
  assert.equal(dichas.at(-1), "1");                       // el 1 de la serie nueva no se toma por «retroceso»
});

test("al cerrar una serie no se corta la voz; el logro solo se dice en la ultima serie del ejercicio", () => {
  const { guia, avanzar, dichas, pantalla } = montar();
  avanzar(100, cuadro({ count: 8 }));
  guia.alCerrarSerie({ logro: frases.logro.mas, ultima: false });
  assert.deepEqual(pantalla.refuerzos, []);
  assert.deepEqual(dichas, ["8"]);
  guia.alCerrarSerie({ logro: frases.logro.mas, ultima: true });
  assert.deepEqual(pantalla.refuerzos, [frases.logro.mas]);
});

test("las frases del archivo cubren todas las claves que el interprete puede emitir", () => {
  const { CORRECCIONES } = require("../../app/static/js/guia/interprete.js");
  for (const c of CORRECCIONES) assert.ok(frases.correcciones[c], `falta la frase de ${c}`);
  assert.ok(frases.direccion.subir && frases.direccion.bajar);
  assert.ok(frases.refuerzo.length >= 3);
  for (const k of ["primera", "mas", "igual", "completo"]) assert.ok(frases.logro[k]);
});

// ------------------------------------------------------------------------------------------------ encuadre por voz (quien no ve)
const { Encuadre } = require("../../app/static/js/guia/encuadre.js");

function montarConEncuadre() {
  const dichas = [];
  const sintetizador = { speak: (f) => { dichas.push(f.text); if (f.onend) f.onend(); }, cancel() {}, getVoices: () => [] };   // termina al instante
  const reloj = { t: 0 };
  const voz = new Voz({ sintetizador, Frase: class { constructor(t) { this.text = t; } }, ahora: () => reloj.t, temporizador: { poner: () => 1, quitar() {} } });
  const guia = new Guia({ frases, voz, ahora: () => reloj.t, vista: {}, encuadre: new Encuadre({ ahora: () => reloj.t }) });
  return { guia, dichas, reloj };
}
const cuerpoCorrido = (cx) => Array.from({ length: 33 }, (_, i) => [cx - 0.15 + (0.3 * (i % 5)) / 4, 0.1 + (0.7 * i) / 32, 0.95]);

test("antes de contar le dice hacia dónde moverse, con las frases del JSON", () => {
  const { guia, dichas } = montarConEncuadre();
  guia.alCuadro(cuadro({ estado_sesion: "validando_postura", landmarks: cuerpoCorrido(0.2) }));
  assert.deepEqual(dichas, [frases.encuadre.izquierda]);
});

test("al empezar a contar deja de guiar el encuadre", () => {
  const { guia, dichas, reloj } = montarConEncuadre();
  reloj.t = 1;
  guia.alCuadro(cuadro({ estado_sesion: "contando", landmarks: cuerpoCorrido(0.2) }));
  assert.deepEqual(dichas, []);
});

test("sin persona pide ponerse frente a la cámara", () => {
  const { guia, dichas } = montarConEncuadre();
  guia.alCuadro({ detectado: false, estado_sesion: "sin_persona" });
  assert.deepEqual(dichas, [frases.encuadre.sin_persona]);
});

test("al quedar bien encuadrada lo confirma una sola vez; reiniciar la serie vuelve a confirmar", () => {
  const { guia, dichas, reloj } = montarConEncuadre();
  guia.alCuadro(cuadro({ estado_sesion: "validando_postura", landmarks: cuerpoCorrido(0.5) }));
  reloj.t = 100; guia.alCuadro(cuadro({ estado_sesion: "validando_postura", landmarks: cuerpoCorrido(0.5) }));
  assert.deepEqual(dichas, [frases.encuadre.completo]);
  guia.reiniciar();
  reloj.t = 5000; guia.alCuadro(cuadro({ estado_sesion: "validando_postura", landmarks: cuerpoCorrido(0.5) }));
  assert.equal(dichas.filter((t) => t === frases.encuadre.completo).length, 2);
});

test("sin encuadre (quien ve) la guía se comporta exactamente como siempre: no dice nada del encuadre", () => {
  const { guia, dichas } = (() => { const m = montar(); return { guia: m.guia, dichas: m.dichas }; })();
  guia.alCuadro(cuadro({ estado_sesion: "validando_postura", landmarks: cuerpoCorrido(0.2) }));
  guia.alCuadro({ detectado: false, estado_sesion: "sin_persona" });
  assert.deepEqual(dichas, []);
});

test("leer() dice el texto largo con la clase de menor prioridad", () => {
  const { guia, dichas } = montarConEncuadre();
  guia.leer("Ejercicio 1 de 3. Sentarse y pararse.");
  guia.leer("");
  assert.deepEqual(dichas, ["Ejercicio 1 de 3. Sentarse y pararse."]);
});
