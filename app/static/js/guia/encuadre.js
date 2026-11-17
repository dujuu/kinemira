/*
 * Guía de encuadre por voz: le dice a la persona hacia dónde moverse para quedar frente a la cámara, sin que tenga que ver la pantalla.
 * Es para quien no ve (perfil sensorial «No ve»); a quien ve, la imagen le basta.
 *
 * Decide con la forma del cuerpo que ya entrega el motor en cada cuadro (33 puntos [x, y, visibilidad], normalizados de 0 a 1); no
 * toca el motor ni pide nada nuevo al servidor. No decide QUÉ decir (las frases están en frases_guia.json, ``encuadre``) ni cuándo
 * hablar (eso es la voz): solo cuál es el problema y, para no repetirse, cuándo vale la pena volver a decirlo.
 *
 * IZQUIERDA Y DERECHA. El video que se muestra va espejado (CSS), pero el cuadro que se envía al motor NO: es el video crudo. En el
 * video crudo, de frente a la cámara, el lado derecho de la persona queda hacia la IZQUIERDA de la imagen. Entonces:
 *     cuerpo hacia el borde izquierdo de la imagen cruda  =>  está desplazado hacia SU derecha  =>  «muévete hacia tu izquierda».
 * Equivale a lo que se ve en un espejo: si te ves corrido a la derecha, estás a tu derecha del centro. Está probado con puntos
 * sintéticos; NO está probado con una persona real frente a una cámara real (hay que hacerlo antes de usarlo: un lado cambiado
 * sería peor que no avisar).
 *
 * Los umbrales son heurísticos y PENDIENTE_VALIDAR con personas reales (sentadas y de pie).
 * Se carga como script clásico (window.Kinemira.Encuadre) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Encuadre = fabrica().Encuadre;
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const VISIBLE = 0.5;            // visibilidad mínima para fiarse de un punto
  const MIN_PUNTOS = 8;           // con menos puntos visibles no hay forma que juzgar
  const BORDE = 0.03;             // un punto a menos de esto del borde de la imagen: el cuerpo se sale
  const ALTO_MAXIMO = 0.95;       // cuerpo casi tan alto como la imagen: está demasiado cerca
  const ALTO_MINIMO = 0.30;       // cuerpo menor que esto: está lejos (sentado ocupa menos, por eso es bajo)
  const DESCENTRADO = 0.20;       // el centro del tronco más lejos que esto del medio de la imagen
  const REPETIR_MS = 7000;        // el mismo aviso no se repite antes de esto
  const TRONCO = [11, 12, 23, 24];

  /**
   * Qué le pasa al encuadre: "atras" | "adelante" | "izquierda" | "derecha" | "completo" | null (no se puede juzgar).
   * @param {Array<[number, number, number]>} landmarks  puntos [x, y, visibilidad] normalizados, en la imagen CRUDA (sin espejar)
   */
  function evaluar(landmarks) {
    if (!Array.isArray(landmarks)) return null;
    const vistos = landmarks.filter((p) => Array.isArray(p) && p[2] >= VISIBLE);
    if (vistos.length < MIN_PUNTOS) return null;
    const xs = vistos.map((p) => p[0]); const ys = vistos.map((p) => p[1]);
    const minX = Math.min(...xs); const maxX = Math.max(...xs);
    const alto = Math.max(...ys) - Math.min(...ys);
    const tocaIzquierda = minX < BORDE; const tocaDerecha = maxX > 1 - BORDE;
    if (alto > ALTO_MAXIMO || (tocaIzquierda && tocaDerecha)) return "atras";
    if (tocaIzquierda) return "izquierda";
    if (tocaDerecha) return "derecha";
    const tronco = TRONCO.map((i) => landmarks[i]).filter((p) => p && p[2] >= VISIBLE);
    const centro = (tronco.length ? tronco.map((p) => p[0]).reduce((a, b) => a + b, 0) / tronco.length : (minX + maxX) / 2);
    if (centro < 0.5 - DESCENTRADO) return "izquierda";
    if (centro > 0.5 + DESCENTRADO) return "derecha";
    if (alto < ALTO_MINIMO) return "adelante";
    return "completo";
  }

  class Encuadre {
    /** @param {object} o  ahora (reloj), repetirMs */
    constructor(o = {}) {
      this.ahora = o.ahora || (() => Date.now());
      this.repetirMs = o.repetirMs || REPETIR_MS;
      this.reiniciar();
    }

    /** Una serie nueva: se vuelve a confirmar cuando la persona queda bien encuadrada. */
    reiniciar() {
      this._ultimo = null;          // última clave dicha
      this._cuando = 0;
      this._confirmado = false;     // «ya te veo completo» ya se dijo
    }

    /**
     * Qué decir en este cuadro, o null si no hay que decir nada. Se llama con cada cuadro; no hace falta filtrar antes.
     * - Un problema se dice al aparecer y, si sigue, cada ``repetirMs``; no antes (la voz va más lenta que el movimiento).
     * - «completo» se dice UNA vez por serie, y solo la primera vez que queda bien (confirma que ya puede empezar).
     * - Sin persona se pide lo mismo, con el mismo ritmo.
     * @param {object} datos  cuadro del motor: ``detectado``, ``landmarks``
     */
    decir(datos) {
      const ahora = this.ahora();
      const clave = datos && datos.detectado === false ? "sin_persona" : evaluar(datos && datos.landmarks);
      if (clave === null) return null;
      if (clave === "completo") {
        if (this._confirmado) return null;
        this._confirmado = true;
        return this._registrar(clave, ahora);
      }
      if (clave === this._ultimo && ahora - this._cuando < this.repetirMs) return null;
      this._confirmado = false;                        // si se vuelve a salir, al volver a quedar bien se confirma otra vez
      return this._registrar(clave, ahora);
    }

    _registrar(clave, ahora) {
      this._ultimo = clave;
      this._cuando = ahora;
      return clave;
    }
  }

  return { Encuadre, evaluar, UMBRALES: { VISIBLE, MIN_PUNTOS, BORDE, ALTO_MAXIMO, ALTO_MINIMO, DESCENTRADO, REPETIR_MS } };
});
