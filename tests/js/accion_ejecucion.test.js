// Pruebas del papel del botón compartido de la pantalla del ejercicio (front/src/lib/accion_ejecucion.js). Módulo ES: se carga con import().
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const cargar = () => import(pathToFileURL(path.join(__dirname, "..", "..", "front", "src", "lib", "accion_ejecucion.js")).href);

test("en pausa el botón siempre es «Seguir», sea cual sea el paso", async () => {
  const { accionSecundaria } = await cargar();
  for (const tipo of ["camara", "tiempo", "declarado", null]) {
    for (const hayFigura of [true, false]) {
      assert.equal(accionSecundaria({ tipo, pausado: true, hayFigura }), "reanudar", `${tipo}/${hayFigura}`);
    }
  }
});

test("un paso declarado ofrece «Terminé», con figura o sin ella", async () => {
  const { accionSecundaria } = await cargar();
  assert.equal(accionSecundaria({ tipo: "declarado", pausado: false, hayFigura: true }), "termine");
  assert.equal(accionSecundaria({ tipo: "declarado", pausado: false, hayFigura: false }), "termine");
});

test("un paso de tiempo siempre se puede pausar, con figura o sin ella", async () => {
  const { accionSecundaria } = await cargar();
  assert.equal(accionSecundaria({ tipo: "tiempo", pausado: false, hayFigura: true }), "pausa");
  assert.equal(accionSecundaria({ tipo: "tiempo", pausado: false, hayFigura: false }), "pausa");
});

test("con cámara y figura se ofrece «Ver ejemplo»; sin figura no hay botón", async () => {
  const { accionSecundaria } = await cargar();
  assert.equal(accionSecundaria({ tipo: "camara", pausado: false, hayFigura: true }), "ver-ejemplo");
  assert.equal(accionSecundaria({ tipo: "camara", pausado: false, hayFigura: false }), null);
});

test("sin paso (o un tipo desconocido) no hay botón", async () => {
  const { accionSecundaria } = await cargar();
  assert.equal(accionSecundaria({ tipo: null, pausado: false, hayFigura: true }), null);
  assert.equal(accionSecundaria({ tipo: "otro", pausado: false, hayFigura: true }), null);
});
