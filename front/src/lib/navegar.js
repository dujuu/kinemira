/*
 * Pide al servidor la misma pantalla con otros datos, sin recargar la página (lo que antes hacía htmx en el compositor de cápsulas).
 * Envía el formulario por POST, lee de la respuesta el bloque de datos de la pantalla y devuelve {props, avisos}; si el servidor
 * contesta con una redirección (p. ej. al guardar) o con algo que no es la misma pantalla, devuelve null y el llamador hace un envío normal.
 */
const BLOQUE = /<script type="application\/json" id="datos-pagina">([\s\S]*?)<\/script>/;

export async function enviarYLeer(formulario, submitter, url, componente) {
  const datos = new FormData(formulario);
  if (submitter && submitter.name) datos.set(submitter.name, submitter.value);
  const respuesta = await fetch(url || formulario.action, { method: "POST", body: datos, credentials: "same-origin", redirect: "manual" });
  if (respuesta.type === "opaqueredirect" || respuesta.status === 0 || (respuesta.status >= 300 && respuesta.status < 400)) return null;
  const html = await respuesta.text();
  const m = BLOQUE.exec(html);
  if (!m) return null;
  const paquete = JSON.parse(m[1]);
  // Otra pantalla (p. ej. «La página caducó» si se perdió la sesión): no es la que se está editando, así que no se mezcla con ella.
  if (componente && paquete.componente !== componente) return null;
  return { props: paquete.props, avisos: paquete.global.avisos, estado: respuesta.status };
}
