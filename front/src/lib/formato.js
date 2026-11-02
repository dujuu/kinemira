/*
 * Fechas, números y edades en español de Chile. Es el equivalente en el navegador de app/utils/formato.py (los filtros de Jinja
 * que usaban las plantillas): mismas salidas, con los nombres de mes que entrega Babel para es_CL («sept» abreviado).
 * tests/js/formato.test.js lo compara con valores calculados por el servidor.
 */
const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"];
const MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const ZONA = "America/Santiago";

/** Año, mes (1-12) y día de 'YYYY-MM-DD...' o de una fecha; null si no se entiende. Igual que `a_fecha` en Python. */
export function aFecha(valor) {
  if (valor instanceof Date) return { y: valor.getFullYear(), m: valor.getMonth() + 1, d: valor.getDate() };
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(valor ?? ""));
  if (!m) return null;
  const y = Number(m[1]), mes = Number(m[2]), d = Number(m[3]);
  const prueba = new Date(Date.UTC(y, mes - 1, d));
  return prueba.getUTCFullYear() === y && prueba.getUTCMonth() === mes - 1 && prueba.getUTCDate() === d ? { y, m: mes, d } : null;
}

/** Partes de un instante en la hora de Chile; null si no es una fecha válida. Una hora sin zona se toma como UTC. */
export function aFechaHoraLocal(valor) {
  if (!valor) return null;
  let texto = String(valor).replace(" ", "T");
  if (!/(Z|[+-]\d{2}:?\d{2})$/.test(texto)) texto += "Z";
  const instante = new Date(texto);
  if (Number.isNaN(instante.getTime())) return null;
  const partes = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
    timeZone: ZONA, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit",
  }).formatToParts(instante).map((p) => [p.type, p.value]));
  return { y: Number(partes.year), m: Number(partes.month), d: Number(partes.day), hh: Number(partes.hour), mm: Number(partes.minute) };
}

const dos = (n) => String(n).padStart(2, "0");

export function fechaHora(valor, vacio = "Sin registro") {
  const f = aFechaHoraLocal(valor);
  return f ? `${f.d} ${MESES_CORTOS[f.m - 1]} ${f.y}, ${dos(f.hh)}:${dos(f.mm)}` : vacio;
}

export function fechaCorta(valor, vacio = "Sin registro") {
  const f = aFechaHoraLocal(valor);
  return f ? `${f.d} ${MESES_CORTOS[f.m - 1]} ${f.y}` : vacio;
}

export function fechaDia(valor, largo = false, vacio = "No registrada") {
  const f = aFecha(valor);
  if (!f) return vacio;
  return largo ? `${f.d} de ${MESES_LARGOS[f.m - 1]} de ${f.y}` : `${f.d} ${MESES_CORTOS[f.m - 1]} ${f.y}`;
}

/** Hoy en Chile como {y, m, d}. Se puede fijar para las pruebas. */
export function hoy(ahora = new Date()) {
  const f = aFechaHoraLocal(ahora.toISOString());
  return { y: f.y, m: f.m, d: f.d };
}

export function edad(nacimiento, ref = hoy()) {
  const f = aFecha(nacimiento);
  if (!f) return null;
  // Años completos, como `relativedelta(hoy, nacimiento).years` (una fecha futura da 0 si falta menos de un año).
  let meses = (ref.y - f.y) * 12 + (ref.m - f.m);
  if (meses > 0 && ref.d < f.d) meses -= 1;
  if (meses < 0 && ref.d > f.d) meses += 1;
  return Math.trunc(meses / 12) + 0;        // «+ 0» evita el -0
}

export function edadTexto(valor, vacio = "") {
  const anios = edad(valor);
  return anios === null ? vacio : `${anios} año${anios === 1 ? "" : "s"}`;
}

/** Número desde un número o un texto con coma o punto decimal; null si no es finito. */
export function aNumero(valor) {
  if (valor === null || valor === undefined || typeof valor === "boolean") return null;
  const texto = typeof valor === "number" ? "" : String(valor).trim().replace(",", ".");
  if (typeof valor !== "number" && texto === "") return null;                // una cadena vacía no es 0
  const n = typeof valor === "number" ? valor : Number(texto);
  return Number.isFinite(n) ? n : null;
}

/** '62,5' / '1,55' / '' (sin ceros sobrantes, coma decimal). */
export function numeroTexto(valor) {
  const n = aNumero(valor);
  if (n === null) return "";
  return String(Number(n.toFixed(2))).replace(".", ",");
}

export function decimalEs(valor, vacio = "No registrado") {
  return numeroTexto(valor) || vacio;
}
