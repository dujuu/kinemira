// Pruebas de lo que la pantalla de evaluación en vivo hace para asignar la sesión a un paciente (front/src/lib/evaluacion_presencial.js).
// Módulo ES: se carga con import(). La pantalla pide el token a POST /evaluacion/en-vivo/sesion y, si algo falla, NO arranca en modo libre
// en silencio: dice por qué (si arrancara igual, el profesional creería que el resultado quedó en la ficha y no se guardaría nada).
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const cargar = () => import(pathToFileURL(path.join(__dirname, "..", "..", "front", "src", "lib", "evaluacion_presencial.js")).href);

const GENERICO = "No pudimos preparar la evaluación. Revisa la conexión e inténtalo de nuevo.";

function respuesta(estado, cuerpo, { json = true } = {}) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: json ? async () => cuerpo : async () => { throw new SyntaxError("no es json"); } };
}

function conFetch(resolver) {
  const llamadas = [];
  const fetch = async (url, opciones) => { llamadas.push({ url, opciones }); return resolver(url, opciones); };
  return { fetch, llamadas };
}

test("pide la sesión con un POST JSON, el token CSRF y solo el paciente y el movimiento", async () => {
  const { pedirSesionAsignada } = await cargar();
  const { fetch, llamadas } = conFetch(() => respuesta(200, { token: "abc", paciente: { id_paciente: 4, nombre_completo: "Rosa Soto" } }));
  const r = await pedirSesionAsignada({ fetch, url: "/evaluacion/en-vivo/sesion", csrf: "csrf-1", idPaciente: 4, tipo: "squat" });
  assert.deepEqual(r, { token: "abc", paciente: { id_paciente: 4, nombre_completo: "Rosa Soto" } });
  assert.equal(llamadas.length, 1);
  const { url, opciones } = llamadas[0];
  assert.equal(url, "/evaluacion/en-vivo/sesion");
  assert.equal(opciones.method, "POST");
  assert.equal(opciones.headers["Content-Type"], "application/json");
  assert.equal(opciones.headers["X-CSRFToken"], "csrf-1");
  assert.equal(opciones.credentials, "same-origin");
  assert.deepEqual(JSON.parse(opciones.body), { id_paciente: 4, tipo: "squat" });      // el navegador no manda ejercicio, modo ni rutina
});

test("si el servidor dice por qué no (422, 404...), ese mensaje es el que se muestra", async () => {
  const { pedirSesionAsignada } = await cargar();
  for (const [estado, mensaje] of [[422, "Ese movimiento aún no está en la biblioteca de ejercicios"], [404, "No encontramos a ese paciente."]]) {
    const { fetch } = conFetch(() => respuesta(estado, { mensaje }));
    await assert.rejects(pedirSesionAsignada({ fetch, url: "/x", csrf: "c", idPaciente: 1, tipo: "squat" }), (e) => e instanceof Error && e.message === mensaje);
  }
});

test("una falla de red o una respuesta que no es lo esperado da el mensaje general, nunca un token vacío", async () => {
  const { pedirSesionAsignada } = await cargar();
  const casos = {
    "sin red": () => { throw new TypeError("Failed to fetch"); },
    "página de error (no es JSON)": () => respuesta(500, null, { json: false }),
    "400 del CSRF": () => respuesta(400, "<html>"),
    "200 sin token": () => respuesta(200, { paciente: { id_paciente: 1 } }),
    "200 con token vacío": () => respuesta(200, { token: "" }),
    "200 con token que no es texto": () => respuesta(200, { token: 5 }),
    "200 sin cuerpo": () => respuesta(200, null),
    "mensaje que no es texto": () => respuesta(422, { mensaje: { raro: true } }),
  };
  for (const [nombre, resolver] of Object.entries(casos)) {
    const { fetch } = conFetch(resolver);
    await assert.rejects(pedirSesionAsignada({ fetch, url: "/x", csrf: "c", idPaciente: 1, tipo: "squat" }), (e) => e instanceof Error && e.message === GENERICO, nombre);
  }
});

test("sin dónde pedir (la ruta no está en el mapa) tampoco arranca", async () => {
  const { pedirSesionAsignada } = await cargar();
  const { fetch, llamadas } = conFetch(() => respuesta(200, { token: "t" }));
  for (const url of ["#", "", undefined, null]) {
    await assert.rejects(pedirSesionAsignada({ fetch, url, csrf: "c", idPaciente: 1, tipo: "squat" }), (e) => e.message === GENERICO);
  }
  assert.equal(llamadas.length, 0);
});

test("el aviso dice en qué ficha se guardará, y nada si no hay paciente elegido", async () => {
  const { avisoDePaciente } = await cargar();
  const pacientes = [{ id_paciente: 1, nombre_completo: "María González" }, { id_paciente: 2, nombre_completo: "José Pérez" }];
  assert.equal(avisoDePaciente(pacientes, 2), "Se guardará en la ficha de José Pérez");
  assert.equal(avisoDePaciente(pacientes, 1), "Se guardará en la ficha de María González");
  for (const nada of ["", null, undefined, 99, "99"]) assert.equal(avisoDePaciente(pacientes, nada), "", String(nada));
  assert.equal(avisoDePaciente([], 1), "");
  assert.equal(avisoDePaciente(undefined, 1), "");
});

test("el paciente elegido se encuentra aunque el selector entregue el id como texto", async () => {
  const { pacienteElegido } = await cargar();
  const pacientes = [{ id_paciente: 1, nombre_completo: "María González" }];
  assert.equal(pacienteElegido(pacientes, "1").nombre_completo, "María González");
  assert.equal(pacienteElegido(pacientes, 1).nombre_completo, "María González");
  assert.equal(pacienteElegido(pacientes, ""), null);
  assert.equal(pacienteElegido(pacientes, "2"), null);
});
