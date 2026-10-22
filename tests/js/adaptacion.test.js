// Pruebas de la adaptacion a la conexion (app/static/js/nucleo/adaptacion.js): puro, con llegadas simuladas.
const test = require("node:test");
const assert = require("node:assert/strict");
const { Adaptacion } = require("../../app/static/js/nucleo/adaptacion.js");

// Simula `segundos` de llegadas a `fps` cuadros por segundo con un ciclo y un tiempo de motor dados.
function simular(a, { fps, cicloMs, backendMs, segundos = 6, desde = 0 }) {
  let ultimo = null;
  for (let t = desde; t < desde + segundos * 1000; t += 1000 / fps) ultimo = a.registrar({ llegadaMs: t, cicloMs, backendMs });
  return ultimo;
}

test("con buena conexion no toca nada: calidad maxima y dos cuadros en vuelo", () => {
  const a = new Adaptacion();
  const r = simular(a, { fps: 24, cicloMs: 45, backendMs: 20 });
  assert.equal(r.calidad, 0.7);
  assert.equal(r.lenta, false);
  assert.ok(r.enVuelo <= 2);
});

test("si el limite es la latencia, primero suma cuadros en vuelo (no baja la calidad)", () => {
  const a = new Adaptacion();
  const r = simular(a, { fps: 12, cicloMs: 230, backendMs: 35, segundos: 2.5 });     // un solo reajuste
  assert.equal(r.enVuelo, 3);
  assert.equal(r.calidad, 0.7);
});

test("si con eso no alcanza, baja la calidad por pasos y nunca por debajo del piso", () => {
  const a = new Adaptacion();
  simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60 });
  assert.equal(a.calidad, 0.3);
  assert.equal(a.enVuelo, 3);
});

test("nunca reduce los cuadros por segundo a proposito: el ajuste solo toca calidad y cuadros en vuelo", () => {
  const a = new Adaptacion();
  const r = simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60 });
  assert.deepEqual(Object.keys(r).sort(), ["calidad", "cambio", "enVuelo", "escala", "lenta"]);     // no hay perilla de fps
});

test("avisa que la conexion esta lenta solo cuando ya agoto todo y sigue bajo el minimo", () => {
  const a = new Adaptacion();
  assert.equal(simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 4 }).lenta, false);    // aun puede ajustar
  assert.equal(simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60, desde: 5000 }).lenta, true);
});

test("si el cuello es el servidor, no encola cuadros (solo agregaria retraso)", () => {
  const a = new Adaptacion();
  const r = simular(a, { fps: 12, cicloMs: 80, backendMs: 70, segundos: 5 });
  assert.equal(r.enVuelo, 1);
  assert.equal(r.calidad, 0.7);
});

test("cuando la conexion mejora recupera la calidad y vuelve a dos cuadros en vuelo", () => {
  const a = new Adaptacion();
  simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60 });
  const r = simular(a, { fps: 24, cicloMs: 45, backendMs: 20, segundos: 150, desde: 70000 });
  assert.equal(r.calidad, 0.7);
  assert.equal(r.escala, 1);
  assert.equal(r.enVuelo, 2);
  assert.equal(r.lenta, false);
});

test("no reajusta mas seguido que cada dos segundos ni con pocas muestras", () => {
  const a = new Adaptacion();
  let cambios = 0;
  for (let t = 0; t < 1900; t += 100) if (a.registrar({ llegadaMs: t, cicloMs: 500, backendMs: 35 }).cambio) cambios++;
  assert.ok(cambios <= 1);
  const b = new Adaptacion();
  for (let t = 0; t < 900; t += 100) assert.equal(b.registrar({ llegadaMs: t, cicloMs: 500, backendMs: 35 }).cambio, false);   // 9 muestras: aun no
});

test("reiniciar vuelve a los valores de partida (cada sesion empieza de cero)", () => {
  const a = new Adaptacion();
  simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60 });
  a.reiniciar();
  assert.deepEqual([a.calidad, a.enVuelo, a.lenta, a.fps], [0.7, 2, false, 0]);
});

test("si bajar la calidad no alcanza, achica la imagen (480 y luego 320 de ancho) antes de rendirse", () => {
  const a = new Adaptacion();
  simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 90 });
  assert.equal(a.calidad, 0.3);
  assert.equal(a.escala, 0.5);
});

test("el tamaño solo se achica con la calidad ya en el piso, y se devuelve antes que la calidad", () => {
  const a = new Adaptacion();
  simular(a, { fps: 11, cicloMs: 150, backendMs: 35, segundos: 6 });
  assert.equal(a.escala, 1);                                         // con 11 fps aun alcanza con bajar la calidad
  const b = new Adaptacion();
  simular(b, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 90 });
  const antes = [];
  for (let t = 100000, i = 0; i < 400; i++, t += 1000 / 24) { b.registrar({ llegadaMs: t, cicloMs: 45, backendMs: 20 }); antes.push([b.escala, b.calidad]); }
  const iCalidad = antes.findIndex(([, c]) => c > 0.3);
  const iEscala = antes.findIndex(([e]) => e === 1);
  assert.ok(iEscala >= 0 && (iCalidad === -1 || iEscala <= iCalidad));
});

test("no recupera nada hasta que la conexion lleva un rato buena seguida", () => {
  const a = new Adaptacion();
  simular(a, { fps: 6, cicloMs: 500, backendMs: 35, segundos: 60 });
  const calidad = a.calidad;
  simular(a, { fps: 24, cicloMs: 45, backendMs: 20, segundos: 4, desde: 65000 });
  assert.equal(a.calidad, calidad);
});
