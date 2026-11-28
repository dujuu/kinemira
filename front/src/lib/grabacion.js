/*
 * Lo que una pantalla con cámara le entrega al transporte para grabar el video del ejercicio: cómo crear el grabador de cada serie y
 * cómo subir lo grabado (app/static/js/nucleo/grabador.js, que se carga antes como script normal). Devuelve null si no hay con qué
 * grabar o a dónde subir: sin esto el transporte no graba nada y el ejercicio es el de siempre.
 */
export function grabacionDelNavegador(urlSubida, csrf) {
  const K = window.Kinemira;
  if (!K || !K.Grabador || !urlSubida || urlSubida === "#") return null;
  return K.Grabador.paraTransporte({ csrf, url: urlSubida });
}
