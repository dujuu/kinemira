/*
 * Mensaje en español, claro y con qué hacer, para cada forma en que puede fallar abrir la cámara. Puro y sin DOM
 * (tests/js/errores_camara.test.js). El texto crudo del navegador («Permission denied», «Requested device not found») está en inglés y
 * no dice qué hacer; si no hay API de cámara (página sin https o navegador viejo) ni siquiera hay error que leer.
 */
export function mensajeDeCamara(err, hayApi = true) {
  if (!hayApi) {
    return "Este navegador o esta dirección no permite usar la cámara. Abre Kinemira con https (o localhost) en un navegador actualizado.";
  }
  switch (err && err.name) {
    case "NotAllowedError":
    case "PermissionDeniedError":
    case "SecurityError":
      return "No hay permiso para usar la cámara. Permítela en el candado junto a la dirección y presiona «Iniciar» de nuevo.";
    case "NotFoundError":
    case "DevicesNotFoundError":
      return "No se encontró ninguna cámara. Conecta una y presiona «Detectar cámaras».";
    case "OverconstrainedError":
    case "ConstraintNotSatisfiedError":
      return "La cámara elegida no está disponible o no admite este ajuste. Elige otra en la lista.";
    case "NotReadableError":
    case "TrackStartError":
    case "AbortError":
      return "La cámara está ocupada por otra aplicación o pestaña. Ciérrala y presiona «Iniciar» de nuevo.";
    default:
      return "No se pudo abrir la cámara. Revisa que esté conectada y permitida, y presiona «Iniciar» de nuevo.";
  }
}
