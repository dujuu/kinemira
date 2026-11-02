/*
 * Arma URLs como `url_for` de Flask. El servidor entrega el mapa de rutas ({endpoint: [{patron, args}]}) y aquí se elige la
 * regla cuyos parámetros están todos presentes (la de más parámetros si hay varias); lo que sobra va a la cadena de consulta.
 * Un endpoint que no existe devuelve '#', igual que `safe_url` en las plantillas.
 */
let mapa = {};

export function fijarRutas(nuevo) { mapa = nuevo || {}; }

export function urlFor(endpoint, parametros = {}) {
  const reglas = (mapa[endpoint] || []).filter((r) => r.args.every((a) => parametros[a] !== undefined && parametros[a] !== null));
  if (!reglas.length) return "#";
  const regla = reglas.reduce((mejor, r) => (r.args.length > mejor.args.length ? r : mejor));
  const extra = new URLSearchParams();
  let ancla = "";
  for (const [clave, valor] of Object.entries(parametros)) {
    if (clave === "_anchor") { ancla = `#${valor}`; continue; }
    if (regla.args.includes(clave) || valor === undefined || valor === null) continue;
    extra.append(clave, String(valor));
  }
  const ruta = regla.patron.replace(/\{(\w+)\}/g, (_, nombre) => encodeURIComponent(String(parametros[nombre])));
  const consulta = extra.toString();
  return ruta + (consulta ? `?${consulta}` : "") + ancla;
}
