// Mensajes de error de la cámara (front/src/lib/errores_camara.js): siempre en español y con qué hacer, nunca el texto crudo del navegador.
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const cargar = () => import(pathToFileURL(path.join(__dirname, "..", "..", "front", "src", "lib", "errores_camara.js")).href);

test("cada error conocido de getUserMedia tiene su propio mensaje en español", async () => {
  const { mensajeDeCamara } = await cargar();
  const vistos = new Set();
  for (const nombre of ["NotAllowedError", "NotFoundError", "OverconstrainedError", "NotReadableError"]) {
    const m = mensajeDeCamara({ name: nombre, message: "Permission denied" });
    assert.ok(!/denied|Requested|undefined/.test(m), m);
    vistos.add(m);
  }
  assert.equal(vistos.size, 4);
});

test("sin API de cámara (sin https o navegador viejo) lo dice", async () => {
  const { mensajeDeCamara } = await cargar();
  assert.match(mensajeDeCamara(new TypeError("Cannot read properties of undefined"), false), /https/);
});

test("un error desconocido, o ninguno, no muestra texto técnico", async () => {
  const { mensajeDeCamara } = await cargar();
  for (const e of [new Error("boom xyz"), undefined, null, {}]) {
    const m = mensajeDeCamara(e);
    assert.match(m, /No se pudo abrir la cámara/);
    assert.ok(!m.includes("boom"));
  }
});
