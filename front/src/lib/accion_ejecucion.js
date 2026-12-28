// Qué papel tiene el botón junto a «Detener» en la pantalla del ejercicio (HU-16: dos acciones como máximo, así que es uno solo).
// Puro: lo usa VistaSesion.vue y lo prueban tests/js/accion_ejecucion.test.js. Orden: la pausa manda; luego el paso declarado
// («Terminé»); un paso de tiempo siempre se puede pausar (la pausa muestra la figura, si hay); uno de cámara con figura, «Ver ejemplo»;
// si no, no hay botón (queda solo «Detener»).
export function accionSecundaria({ tipo, pausado, hayFigura }) {
  if (pausado) return "reanudar";
  if (tipo === "declarado") return "termine";
  if (tipo === "tiempo") return "pausa";
  if (tipo === "camara" && hayFigura) return "ver-ejemplo";
  return null;
}
