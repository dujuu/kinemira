// Pruebas del interprete de la guia (app/static/js/guia/interprete.js): puro, la hora se pasa en cada cuadro.
const test = require("node:test");
const assert = require("node:assert/strict");
const { Interprete } = require("../../app/static/js/guia/interprete.js");

const cuadro = (extra = {}) => ({ detectado: true, estado_sesion: "contando", count: 0, direccion_sugerida: null, movimiento_brusco: false,
  alerta_asimetria: false, repeticion_incompleta: false, errores_forma: [], ...extra });
const tronco = [{ nombre: "inclinacion_tronco", alerta: true, mensaje: "Tronco muy inclinado" }];

// Alimenta cuadros a ~20 por segundo durante `ms` y junta los eventos.
function correr(it, desde, ms, datos) {
  const eventos = [];
  for (let t = desde; t < desde + ms; t += 50) for (const e of it.procesar(typeof datos === "function" ? datos(t) : datos, t)) eventos.push({ ...e, t });
  return eventos;
}
const de = (eventos, tipo) => eventos.filter((e) => e.tipo === tipo);

test("anuncia la repeticion una sola vez, aunque el contador siga en el mismo valor en miles de cuadros", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 2000, cuadro({ count: 1 }));
  assert.equal(de(ev, "repeticion").length, 1);
  assert.equal(de(ev, "repeticion")[0].conteo, 1);
});

test("una repeticion sin ninguna alerta es buena; con una alerta en el camino, no", () => {
  const it = new Interprete();
  assert.equal(de(correr(it, 0, 100, cuadro({ count: 1 })), "repeticion")[0].buena, true);
  correr(it, 100, 100, cuadro({ count: 1, movimiento_brusco: true }));
  assert.equal(de(correr(it, 200, 100, cuadro({ count: 2 })), "repeticion")[0].buena, false);
  correr(it, 300, 100, cuadro({ count: 2, alerta_asimetria: true }));
  assert.equal(de(correr(it, 400, 100, cuadro({ count: 3 })), "repeticion")[0].buena, false);
});

test("una repeticion marcada incompleta por el motor no es buena", () => {
  const it = new Interprete();
  assert.equal(de(correr(it, 0, 100, cuadro({ count: 1, repeticion_incompleta: true })), "repeticion")[0].buena, false);
});

test("el refuerzo positivo llega cada tantas repeticiones buenas, nunca con alertas, y rota las frases", () => {
  const it = new Interprete();
  const indices = [];
  for (let n = 1; n <= 7; n++) {
    for (const e of correr(it, n * 1000, 100, cuadro({ count: n }))) if (e.tipo === "refuerzo") indices.push([n, e.indice]);
  }
  assert.deepEqual(indices, [[3, 0], [6, 1]]);               // 3.ª y 6.ª buenas seguidas
  const mala = new Interprete();
  correr(mala, 0, 100, cuadro({ count: 1 })); correr(mala, 1000, 100, cuadro({ count: 2 }));
  correr(mala, 2000, 100, cuadro({ count: 2, movimiento_brusco: true }));
  const ev = correr(mala, 2100, 100, cuadro({ count: 3 }));
  assert.equal(de(ev, "refuerzo").length, 0);               // la mala corta la racha
});

test("anuncia la direccion solo cuando cambia y no encima del numero", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 3000, (t) => cuadro({ direccion_sugerida: t < 1000 ? "bajar" : t < 2000 ? "subir" : "bajar" }));
  assert.deepEqual(de(ev, "direccion").map((e) => e.valor), ["bajar", "subir", "bajar"]);
  const b = new Interprete();
  const ev2 = correr(b, 0, 600, (t) => cuadro({ count: t >= 100 ? 1 : 0, direccion_sugerida: t >= 100 ? "bajar" : "subir" }));
  assert.equal(de(ev2, "direccion").filter((e) => e.valor === "bajar").length, 0);   // justo tras el conteo se calla
});

test("una falla que dura un destello no se muestra", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 3000, (t) => cuadro({ errores_forma: t >= 1000 && t < 1200 ? tronco : [] }));
  assert.equal(de(ev, "correccion").length, 0);
});

test("una falla sostenida se muestra una vez y no parpadea cuando el valor oscila alrededor del umbral", () => {
  const it = new Interprete();
  // oscila: 150 ms con falla, 100 ms sin ella, durante 5 segundos
  const ev = correr(it, 0, 5000, (t) => cuadro({ errores_forma: (t % 250) < 150 ? tronco : [] }));
  const c = de(ev, "correccion");
  assert.equal(c.filter((e) => e.clave === "tronco" && !e.repetir).length, 1);
  assert.equal(c.filter((e) => e.clave === null).length, 0);          // nunca se borra mientras siga oscilando
});

test("la correccion mostrada se mantiene un minimo y despues se borra sola cuando la falla desaparece", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 8000, (t) => cuadro({ errores_forma: t < 1000 ? tronco : [] }));
  const mostrar = de(ev, "correccion").find((e) => e.clave === "tronco");
  const borrar = de(ev, "correccion").find((e) => e.clave === null);
  assert.ok(mostrar && borrar);
  assert.ok(borrar.t - mostrar.t >= 3000);                             // mantenida al menos 3 s
});

test("se muestra una sola correccion a la vez, la mas importante, y solo cambia tras el minimo", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 6000, (t) => cuadro({ alerta_asimetria: true, movimiento_brusco: t >= 1000 }));
  const claves = de(ev, "correccion").filter((e) => e.clave && !e.repetir).map((e) => e.clave);
  assert.deepEqual(claves, ["asimetria"]);          // asimetria sigue activa: no se cambia a la otra mientras la primera siga vigente
  const b = new Interprete();
  const ev2 = correr(b, 0, 8000, (t) => cuadro({ movimiento_brusco: t < 800, alerta_asimetria: t >= 700 }));
  const secuencia = de(ev2, "correccion").filter((e) => e.clave && !e.repetir).map((e) => e.clave);
  assert.deepEqual(secuencia, ["brusco", "asimetria"]);                // cambia cuando la primera ya no esta y paso el minimo
});

test("si la misma falla sigue, se repite espaciada y no en cada cuadro", () => {
  const it = new Interprete();
  const ev = correr(it, 0, 25000, cuadro({ errores_forma: tronco }));
  assert.equal(de(ev, "correccion").filter((e) => !e.repetir).length, 1);
  assert.equal(de(ev, "correccion").filter((e) => e.repetir).length, 2);   // a los 10 s y a los 20 s
});

test("sin persona o validando la postura se borra lo mostrado y no se corrige nada", () => {
  const it = new Interprete();
  correr(it, 0, 1000, cuadro({ errores_forma: tronco }));
  const ev = it.procesar({ detectado: false, estado_sesion: "persona_perdida", count: 2 }, 1100);
  assert.deepEqual(ev, [{ tipo: "correccion", clave: null, repetir: false }]);
  assert.deepEqual(it.procesar(cuadro({ estado_sesion: "validando_postura", errores_forma: tronco }), 1200), []);
});

test("el contador que vuelve a cero (sesion nueva) no se toma por repeticiones", () => {
  const it = new Interprete();
  correr(it, 0, 100, cuadro({ count: 5 }));
  assert.equal(de(correr(it, 100, 100, cuadro({ count: 0 })), "repeticion").length, 0);
  assert.equal(de(correr(it, 200, 100, cuadro({ count: 1 })), "repeticion").length, 1);
});

test("los ejercicios que el motor no evalua en forma (sin errores_forma) no fallan", () => {
  const it = new Interprete();
  assert.doesNotThrow(() => it.procesar({ detectado: true, count: 1 }, 0));
});
