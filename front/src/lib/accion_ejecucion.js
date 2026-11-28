// Qué papel tiene el botón junto a «Detener» en la pantalla del ejercicio (HU-16: dos acciones como máximo, así que es uno solo).
// Puro: lo usa VistaSesion.vue y lo prueban tests/js/accion_ejecucion.test.js. Orden: la pausa manda; luego el paso declarado
// («Terminé»); en un paso de cámara o de tiempo con figura, «Ver ejemplo»; si no, no hay botón (queda solo «Detener»).
export function accionSecundaria({ tipo, pausado, hayFigura }) {
  if (pausado) return "reanudar";
  if (tipo === "declarado") return "termine";
  if ((tipo === "camara" || tipo === "tiempo") && hayFigura) return "ver-ejemplo";
  return null;
}
