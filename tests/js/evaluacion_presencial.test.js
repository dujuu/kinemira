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

// ------------------------------------------------------------------------------ el token de cada sesión (ronda de arreglos 1)
// Review Focus 6, mitad del navegador: lo que se guarda va al paciente de ESA sesión. El token de una sesión no puede arrastrarse a la siguiente:
// «Ninguno» después de un paciente no guarda nada, y otro paciente pide su propio token.
const PACIENTES = [{ id_paciente: 1, nombre_completo: "María González" }, { id_paciente: 2, nombre_completo: "José Pérez" }];

function pedidor({ falla = false } = {}) {
  const llamadas = [];
  const pedir = async (idPaciente) => {
    llamadas.push(idPaciente);
    if (falla) throw new Error("No pudimos preparar la evaluación.");
    return { token: `token-del-${idPaciente}-n${llamadas.length}`, paciente: null };
  };
  return { pedir, llamadas };
}

test("la evaluación de una rutina conserva su token firmado y nunca pide otro", async () => {
  const { crearTokenDeSesion } = await cargar();
  const { pedir, llamadas } = pedidor();
  const sesion = crearTokenDeSesion({ tokenFijo: "el-de-la-rutina", pacientes: [], pedir });
  assert.equal(sesion.token, "el-de-la-rutina");
  assert.equal(await sesion.preparar(""), "el-de-la-rutina");
  assert.equal(await sesion.preparar(1), "el-de-la-rutina");              // aunque algo eligiera un paciente: ese token manda
  assert.equal(sesion.token, "el-de-la-rutina");
  assert.deepEqual(llamadas, []);
});

test("antes de iniciar no hay token, y sin paciente elegido tampoco después", async () => {
  const { crearTokenDeSesion } = await cargar();
  const { pedir, llamadas } = pedidor();
  const sesion = crearTokenDeSesion({ tokenFijo: null, pacientes: PACIENTES, pedir });
  assert.equal(sesion.token, null);
  for (const nada of ["", null, undefined, 99, "99"]) {                   // «Ninguno» o un id que no es de esta lista
    assert.equal(await sesion.preparar(nada), null, String(nada));
    assert.equal(sesion.token, null);
  }
  assert.deepEqual(llamadas, []);
});

test("un paciente pide su token; «Ninguno» después NO arrastra ese token (no se guarda nada)", async () => {
  const { crearTokenDeSesion } = await cargar();
  const { pedir, llamadas } = pedidor();
  const sesion = crearTokenDeSesion({ tokenFijo: null, pacientes: PACIENTES, pedir });
  assert.equal(await sesion.preparar(1), "token-del-1-n1");
  assert.equal(sesion.token, "token-del-1-n1");
  assert.equal(await sesion.preparar(""), null);                          // el token de María no puede viajar en la sesión siguiente
  assert.equal(sesion.token, null);
  assert.deepEqual(llamadas, [1]);
});

test("otro paciente vuelve a pedir su propio token, y el mismo paciente también (cada sesión es nueva)", async () => {
  const { crearTokenDeSesion } = await cargar();
  const { pedir, llamadas } = pedidor();
  const sesion = crearTokenDeSesion({ tokenFijo: null, pacientes: PACIENTES, pedir });
  assert.equal(await sesion.preparar(1), "token-del-1-n1");
  assert.equal(await sesion.preparar("2"), "token-del-2-n2");              // el selector puede entregar el id como texto; se pide con el id de la lista
  assert.equal(sesion.token, "token-del-2-n2");
  assert.equal(await sesion.preparar(2), "token-del-2-n3");
  assert.deepEqual(llamadas, [1, 2, 2]);
});

test("si el servidor no da la sesión se lanza el error y no queda ningún token (tampoco el de la vez anterior)", async () => {
  const { crearTokenDeSesion } = await cargar();
  const bueno = pedidor();
  let rota = false;
  const pedir = async (id) => { if (rota) throw new Error("Ese movimiento aún no está en la biblioteca de ejercicios"); return bueno.pedir(id); };
  const sesion = crearTokenDeSesion({ tokenFijo: null, pacientes: PACIENTES, pedir });
  assert.equal(await sesion.preparar(1), "token-del-1-n1");
  rota = true;
  await assert.rejects(sesion.preparar(2), (e) => e.message === "Ese movimiento aún no está en la biblioteca de ejercicios");
  assert.equal(sesion.token, null);                                       // la pantalla no arranca; si arrancara, no llevaría el token de María
  rota = false;
  assert.equal(await sesion.preparar(2), "token-del-2-n2");                // y un reintento funciona
});

test("el movimiento se pide con lo que la pantalla muestra al iniciar (el pedido recibe solo el id del paciente)", async () => {
  const { crearTokenDeSesion } = await cargar();
  let recibido;
  const sesion = crearTokenDeSesion({ tokenFijo: null, pacientes: PACIENTES, pedir: async (...args) => { recibido = args; return { token: "t" }; } });
  await sesion.preparar("2");
  assert.deepEqual(recibido, [2]);
});

// ------------------------------------------------------------------------------ movimientos sin ejercicio en la biblioteca (ronda 1)
const ORDEN = ["squat", "pushup", "sit_to_stand", "ankle_pump", "knee_flexion"];

test("sin la lista de la biblioteca (no se pudo leer) todo movimiento se ofrece, como antes", async () => {
  const { tieneEjercicio } = await cargar();
  for (const lista of [null, undefined, "no es lista"]) assert.equal(tieneEjercicio(lista, "squat"), true, String(lista));
});

test("un movimiento tiene ejercicio solo si la biblioteca lo trae; el de depuración nunca", async () => {
  const { tieneEjercicio } = await cargar();
  const biblioteca = ["ankle_pump", "sit_to_stand"];
  assert.equal(tieneEjercicio(biblioteca, "ankle_pump"), true);
  assert.equal(tieneEjercicio(biblioteca, "squat"), false);
  assert.equal(tieneEjercicio(biblioteca, "dibujar_articulaciones"), false);
  assert.equal(tieneEjercicio([], "squat"), false);
});

test("al elegir un paciente no queda seleccionado un movimiento que no sirve: pasa al primero disponible", async () => {
  const { movimientoParaPaciente } = await cargar();
  const biblioteca = ["ankle_pump", "sit_to_stand"];
  assert.equal(movimientoParaPaciente({ movimientos: biblioteca, tipo: "squat", orden: ORDEN }), "sit_to_stand");      // el primero de la lista de la pantalla
  assert.equal(movimientoParaPaciente({ movimientos: biblioteca, tipo: "ankle_pump", orden: ORDEN }), "ankle_pump");   // si sirve, no se mueve
  assert.equal(movimientoParaPaciente({ movimientos: biblioteca, tipo: "dibujar_articulaciones", orden: ORDEN }), "sit_to_stand");
});

test("sin ningún movimiento disponible, o sin la lista, la selección no cambia (el servidor responderá con el motivo)", async () => {
  const { movimientoParaPaciente } = await cargar();
  assert.equal(movimientoParaPaciente({ movimientos: [], tipo: "squat", orden: ORDEN }), "squat");
  assert.equal(movimientoParaPaciente({ movimientos: null, tipo: "squat", orden: ORDEN }), "squat");
});

test("la opción sin ejercicio lleva la marca; la que sirve, no", async () => {
  const { textoDeMovimiento } = await cargar();
  assert.equal(textoDeMovimiento("Sentadilla", true), "Sentadilla (sin ejercicio en la biblioteca)");
  assert.equal(textoDeMovimiento("Sentadilla", false), "Sentadilla");
});

test("al cambiar de paciente no queda a la vista el resultado del anterior", async () => {
  const { limpiarResultado } = await cargar();
  const ui = { contador: 7, angulo: "90°", gauge: 60, semaforo: "verde", alertas: [{}], diagnostico: "x", estadoTexto: "Resultado guardado (7 repeticiones).", activa: false, tipo: "squat" };
  limpiarResultado(ui);
  assert.deepEqual([ui.contador, ui.angulo, ui.gauge, ui.semaforo, ui.alertas, ui.tipo], [0, "-", 0, "gris", [], "squat"]);
  assert.ok(!/guardado/i.test(ui.estadoTexto));
});

test("el resultado guardado dice en la ficha de quién quedó", async () => {
  const { mensajeGuardado } = await cargar();
  const pacientes = [{ id_paciente: 4, nombre_completo: "Ana Soto" }];
  assert.equal(mensajeGuardado({ guardado: true, mensaje: "Resultado guardado (7 repeticiones)." }, pacientes, 4), "Resultado guardado (7 repeticiones). Quedó en la ficha de Ana Soto.");
  assert.equal(mensajeGuardado({ guardado: false, mensaje: "Sin actividad registrada: no se guardó nada." }, pacientes, 4), "Sin actividad registrada: no se guardó nada.");
  assert.equal(mensajeGuardado({ guardado: true, mensaje: "Resultado guardado (7 repeticiones)." }, [], ""), "Resultado guardado (7 repeticiones).");
});
