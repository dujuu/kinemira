// Guarda contra el doble clic en los botones de la sesión supervisada (front/src/lib/clic_repetido.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const cargar = () => import(pathToFileURL(path.join(__dirname, "..", "..", "front", "src", "lib", "clic_repetido.js")).href);

test("un doble clic en «Terminó» vale por uno: no da por hecha la serie siguiente", async () => {
  const { crearGuardia } = await cargar();
  let ahora = 1000;
  const permite = crearGuardia(() => ahora);
  assert.equal(permite({ detail: 1 }, "termine"), true);
  ahora += 120;
  assert.equal(permite({ detail: 2 }, "termine"), false);
  ahora += 400;                                                 // dos clics lentos: el navegador ya no los cuenta como dobles
  assert.equal(permite({ detail: 1 }, "termine"), false);
  ahora += 2000;
  assert.equal(permite({ detail: 1 }, "termine"), true);
});

test("otro botón, enseguida, sí funciona: detener nunca se queda bloqueado por el clic anterior", async () => {
  const { crearGuardia } = await cargar();
  const permite = crearGuardia(() => 5000);
  assert.equal(permite({ detail: 1 }, "termine"), true);
  assert.equal(permite({ detail: 1 }, "detener"), true);
  assert.equal(permite({ detail: 0 }, "comenzar"), true);       // con el teclado `detail` es 0
});
