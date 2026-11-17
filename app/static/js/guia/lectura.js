/*
 * Lectura del ejercicio en voz alta, para quien no ve: arma UN texto con lo que la pantalla muestra al presentar el ejercicio (en qué
 * número va, su nombre, cuánto hacer y los pasos) y cómo empezar o detener. Las frases fijas viven en frases_guia.json (``lectura``).
 * Es puro: no habla ni toca la pantalla (eso es la voz y la vista). Se carga como script clásico (window.Kinemira.Lectura) y como
 * módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Lectura = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /** Cierra la frase con punto si no lleva signo: la voz hace la pausa donde hay puntuación. */
  const frase = (texto) => {
    const t = String(texto || "").trim();
    return t && !/[.!?¡¿…:]$/.test(t) ? `${t}.` : t;
  };

  /**
   * @param {object} vm       modelo de vista del ejecutor: ``numero``, ``total`` y ``paso`` ({nombre, dosis_texto, apoyo_texto, instrucciones})
   * @param {object} frases   frases_guia.json: ``lectura`` {ejercicio, como, empezar}
   * @returns {string} el texto a leer ("" si no hay ejercicio que leer)
   */
  function textoDelEjercicio(vm, frases) {
    const paso = vm && vm.paso;
    if (!paso || !paso.nombre) return "";
    const L = (frases && frases.lectura) || {};
    const encabezado = (L.ejercicio || "").replace("{numero}", vm.numero).replace("{total}", vm.total);
    const pasos = Array.isArray(paso.instrucciones) ? paso.instrucciones : [];
    return [encabezado, paso.nombre, paso.dosis_texto, paso.apoyo_texto, pasos.length ? L.como : "", ...pasos, L.empezar]
      .map(frase).filter(Boolean).join(" ");
  }

  return { textoDelEjercicio, frase };
});
