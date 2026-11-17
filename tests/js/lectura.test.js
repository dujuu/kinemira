// Pruebas de la lectura del ejercicio (app/static/js/guia/lectura.js): sin navegador.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { textoDelEjercicio, frase } = require("../../app/static/js/guia/lectura.js");

const frases = JSON.parse(fs.readFileSync(path.join(__dirname, "../../app/static/datos/frases_guia.json"), "utf8"));
const vm = { numero: 2, total: 5, paso: { nombre: "Sentarse y pararse", dosis_texto: "10 repeticiones", apoyo_texto: "Con apoyo de una silla",
  instrucciones: ["Siéntese en una silla", "Póngase de pie despacio."] } };

test("arma un solo texto con el número, el nombre, la dosis, los pasos y cómo empezar", () => {
  const t = textoDelEjercicio(vm, frases);
  assert.ok(t.startsWith("Ejercicio 2 de 5. Sentarse y pararse. 10 repeticiones. Con apoyo de una silla. Así se hace. Siéntese en una silla. Póngase de pie despacio."));
  assert.ok(t.endsWith(frases.lectura.empezar) && t.includes("Escape"));
});

test("cada parte termina en punto para que la voz haga la pausa, sin duplicar el que ya trae", () => {
  assert.equal(frase("Sube"), "Sube.");
  assert.equal(frase("Sube."), "Sube.");
  assert.equal(frase("¿Listo?"), "¿Listo?");
  assert.equal(frase("   "), "");
  assert.equal(frase(null), "");
});

test("sin instrucciones no dice «Así se hace»; sin apoyo ni dosis salta esas partes", () => {
  const t = textoDelEjercicio({ numero: 1, total: 1, paso: { nombre: "Caminar", instrucciones: [] } }, frases);
  assert.ok(!t.includes(frases.lectura.como) && t.startsWith("Ejercicio 1 de 1. Caminar. Cuando estés listo"));
});

test("sin ejercicio no hay nada que leer", () => {
  assert.equal(textoDelEjercicio({}, frases), "");
  assert.equal(textoDelEjercicio(null, frases), "");
  assert.equal(textoDelEjercicio({ paso: {} }, frases), "");
});

test("sin las frases fijas igual lee el ejercicio (no depende del JSON para no quedar en silencio)", () => {
  assert.equal(textoDelEjercicio(vm, {}), "Sentarse y pararse. 10 repeticiones. Con apoyo de una silla. Siéntese en una silla. Póngase de pie despacio.");
});
