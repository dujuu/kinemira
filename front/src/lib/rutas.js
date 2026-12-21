/*
 * Arma URLs como `url_for` de Flask. El servidor entrega el mapa de rutas ({endpoint: [{patron, args}]}) y aquí se elige la
 * regla cuyos parámetros están todos presentes (la de más parámetros si hay varias); lo que sobra va a la cadena de consulta.
 * Un endpoint que no existe devuelve '#', igual que `safe_url` en las plantillas.
 */
let mapa = {};

export function fijarRutas(nuevo) { mapa = nuevo || {}; }

/* ¿El rol de quien mira esta pantalla puede usar ese endpoint? (el servidor solo entrega las rutas de su rol; sin esto el enlace sería «#»). */
export function hayRuta(endpoint) { return Boolean(mapa[endpoint] && mapa[endpoint].length); }

/* Inicio del rol actual (kinesiólogo o administrador). */
export function urlInicio() { return urlFor(hayRuta("kine.inicio") ? "kine.inicio" : "admin.inicio"); }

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
