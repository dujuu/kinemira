/*
 * Lo que la pantalla de evaluación en vivo hace para asignar la sesión a un paciente (el resultado queda en su ficha como «presencial»).
 * Puro y sin DOM, para probarlo con node:test (tests/js/evaluacion_presencial.test.js).
 *
 * Del navegador solo salen el paciente y el movimiento: el servidor decide el ejercicio, el modo y de quién es la sesión (app/blueprints/vision.py),
 * y firma un token. Si no lo da, la pantalla NO arranca en modo libre en silencio: el profesional creería que el resultado queda en la ficha.
 */
const GENERICO = "No pudimos preparar la evaluación. Revisa la conexión e inténtalo de nuevo.";

/** El paciente del selector (su valor puede ser número o texto) o null si no hay uno elegido. */
export function pacienteElegido(pacientes, id) {
  if (id === "" || id === null || id === undefined) return null;
  return (pacientes || []).find((p) => String(p.id_paciente) === String(id)) || null;
}

/** «Se guardará en la ficha de {nombre}», o vacío si no hay paciente elegido. */
export function avisoDePaciente(pacientes, id) {
  const paciente = pacienteElegido(pacientes, id);
  return paciente ? `Se guardará en la ficha de ${paciente.nombre_completo}` : "";
}

/**
 * El token de la sesión que está por empezar. Es lo que decide a QUIÉN se guarda lo que se mida (el servidor solo guarda con un token), así
 * que su ciclo de vida es lo más delicado de la pantalla: cada «Iniciar» llama a `preparar` y empieza de cero, de modo que el token de la
 * sesión anterior NUNCA se arrastra («Ninguno» después de un paciente no guarda nada) y si el servidor no da el nuevo no queda ninguno.
 *
 * `tokenFijo` es el de una evaluación abierta desde una rutina (manda siempre, no se pide otro). `pedir(idPaciente)` es quien lo pide al
 * servidor (`pedirSesionAsignada` con el movimiento de ese momento) y devuelve `{token}` o lanza. `token` es lo que viaja al iniciar la
 * sesión de tiempo real y al detenerla.
 */
export function crearTokenDeSesion({ tokenFijo, pacientes, pedir }) {
  let token = tokenFijo || null;
  return {
    get token() { return token; },
    /** Token para la sesión que empieza: el fijo, el de un paciente recién pedido, o null (sin paciente: modo libre). Lanza si el servidor no lo da. */
    async preparar(idElegido) {
      if (tokenFijo) return token;
      token = null;                                   // nada de la sesión anterior sobrevive a este punto
      const paciente = pacienteElegido(pacientes, idElegido);
      if (paciente) token = (await pedir(paciente.id_paciente)).token;
      return token;
    },
  };
}

/** ¿Hay un ejercicio en la biblioteca para ese movimiento? Sin la lista (no se pudo leer) se supone que sí: el servidor responde con el motivo. */
export function tieneEjercicio(movimientos, tipo) {
  return !Array.isArray(movimientos) || movimientos.includes(tipo);
}

/** El movimiento que queda seleccionado al elegir un paciente: el mismo si sirve; si no, el primero de `orden` (el de la lista de la pantalla) que sirva. */
export function movimientoParaPaciente({ movimientos, tipo, orden }) {
  if (tieneEjercicio(movimientos, tipo)) return tipo;
  return orden.find((m) => tieneEjercicio(movimientos, m)) || tipo;
}

/** Texto de una opción del selector de movimiento; con paciente elegido y sin ejercicio en la biblioteca lleva la marca. */
export function textoDeMovimiento(nombre, sinEjercicio) {
  return sinEjercicio ? `${nombre} (sin ejercicio en la biblioteca)` : nombre;
}

/**
 * Pide al servidor la sesión de ese paciente y movimiento. Devuelve `{ token, paciente }`; si algo falla lanza un Error cuyo mensaje es
 * lo que se le muestra al profesional (el del servidor si lo dio, si no uno general). Nunca devuelve un token vacío.
 */
export async function pedirSesionAsignada({ fetch, url, csrf, idPaciente, tipo }) {
  if (!url || url === "#") throw new Error(GENERICO);
  let respuesta;
  try {
    respuesta = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify({ id_paciente: idPaciente, tipo }),
    });
  } catch (error) {
    throw new Error(GENERICO);
  }
  let cuerpo = null;
  try { cuerpo = await respuesta.json(); } catch (error) { /* una página de error no es JSON */ }
  if (!respuesta.ok) {
    const mensaje = cuerpo && typeof cuerpo === "object" ? cuerpo.mensaje : null;
    throw new Error(typeof mensaje === "string" && mensaje ? mensaje : GENERICO);
  }
  if (!cuerpo || typeof cuerpo.token !== "string" || !cuerpo.token) throw new Error(GENERICO);
  return { token: cuerpo.token, paciente: cuerpo.paciente || null };
}

/** Deja la pantalla sin resultado: al cambiar de paciente, el contador y el «Resultado guardado» de la persona anterior parecerían de la nueva. */
export function limpiarResultado(ui) {
  Object.assign(ui, { contador: 0, angulo: "-", gauge: 0, semaforo: "gris", alertas: [], diagnostico: "", estadoTexto: "Presiona «Iniciar» cuando estén listos." });
}

/** Lo que respondió el servidor al terminar, con el nombre de la ficha en que quedó (si se guardó y había paciente elegido). */
export function mensajeGuardado(respuesta, pacientes, id) {
  const mensaje = (respuesta && respuesta.mensaje) || "";
  const paciente = pacienteElegido(pacientes, id);
  return respuesta && respuesta.guardado && paciente ? `${mensaje} Quedó en la ficha de ${paciente.nombre_completo}.` : mensaje;
}
