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
