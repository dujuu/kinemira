// Un doble clic (o un segundo clic por si acaso) sobre el mismo botón vale por uno. En la sesión supervisada el botón «Terminó» queda en el
// mismo lugar al empezar la serie siguiente: el segundo clic la daba por hecha sin que la persona la hiciera.
// Solo mira el MISMO botón: pulsar otro enseguida (por ejemplo «Detener la sesión») siempre funciona.
export const ESPERA_MISMO_BOTON_MS = 1000;

export function crearGuardia(ahora = () => performance.now()) {
  let ultima = null;
  let cuando = 0;
  return function permite(evento, nombre) {
    const repetido = ultima === nombre && ((evento && evento.detail > 1) || ahora() - cuando < ESPERA_MISMO_BOTON_MS);
    if (repetido) return false;
    ultima = nombre;
    cuando = ahora();
    return true;
  };
}
