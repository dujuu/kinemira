/*
 * Guía de la sesión (HU-18, HU-19, HU-20, HU-22): une el intérprete (qué pasó), las frases (cómo decirlo), la voz (cuándo
 * hablar) y la pantalla (qué mostrar). La usan igual la persona mayor, la sesión supervisada y la cámara libre del
 * kinesiólogo; cada una le da su propia «vista» con dos funciones:
 *     mostrarCorreccion(texto | null)     mostrarRefuerzo(texto)
 * Todo lo que se dice también queda en pantalla: la voz es una ayuda, nunca la única vía (si no hay voz, se ve igual).
 *
 * Las frases viven en app/static/datos/frases_guia.json y las entrega el servidor; no hay texto escrito aquí.
 * Se carga como script clásico (window.Kinemira.Guia) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica(require("./interprete.js"), require("../nucleo/voz.js"));
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Guia = fabrica(raiz.Kinemira.Interprete, raiz.Kinemira.Voz);
  }
})(typeof self !== "undefined" ? self : this, function (modInterprete, modVoz) {
  "use strict";

  const { Interprete } = modInterprete;

  class Guia {
    /**
     * @param {object} o  frases (del JSON), voz (instancia de Voz), vista, ahora (reloj) y, para quien no ve, ``encuadre`` (instancia
     *                    de Encuadre: le dice hacia dónde moverse mientras aún no empieza el conteo)
     */
    constructor(o) {
      this.frases = o.frases;
      this.voz = o.voz;
      this.vista = o.vista || {};
      this.encuadre = o.encuadre || null;
      this.ahora = o.ahora || (() => Date.now());
      this.interprete = new Interprete(o.interprete);
    }

    /** Una serie nueva: el motor empieza otra sesión con el contador en cero. */
    reiniciar() {
      this.interprete.reiniciar();
      if (this.encuadre) this.encuadre.reiniciar();
      this._mostrar(null);
    }

    /** Un cuadro procesado por el motor. */
    alCuadro(datos) {
      for (const e of this.interprete.procesar(datos, this.ahora())) this._atender(e);
      this._encuadrar(datos);
    }

    /** Antes de que empiece el conteo, a quien no ve se le dice hacia dónde moverse (la imagen no le sirve). */
    _encuadrar(datos) {
      if (!this.encuadre || datos.estado_sesion === "contando") return;
      const clave = this.encuadre.decir(datos);
      const texto = clave && this.frases.encuadre && this.frases.encuadre[clave];
      if (texto) this.voz.decir(texto, { clase: "ENCUADRE" });
    }

    /** Lee en voz alta un texto largo (el ejercicio entero, para quien no ve). Es lo menos urgente: cede ante cualquier otra cosa. */
    leer(texto) {
      if (texto) this.voz.decir(texto, { clase: "LECTURA" });
    }

    /** Lo que el servidor dice al guardar la serie («hoy hiciste más que la vez pasada»). */
    alLogro(texto) {
      if (!texto) return;
      this._mostrarRefuerzo(texto);
      this.voz.decir(texto, { clase: "REFUERZO" });
    }

    /**
     * Terminó una serie. NO se corta la voz (el número de la última repetición aún se está diciendo); se borra la corrección
     * y, si era la última serie del ejercicio, se reconoce el logro.
     */
    alCerrarSerie({ logro, ultima }) {
      this._mostrar(null);
      if (ultima) this.alLogro(logro);
    }

    /** La sesión se detuvo: se calla y se borra lo que quedó en pantalla. */
    alCerrar() {
      this.voz.detener();
      this._mostrar(null);
    }

    _atender(e) {
      const f = this.frases;
      switch (e.tipo) {
        case "repeticion":
          this.voz.decir(String(e.conteo), { clase: "CONTEO" });
          break;
        case "direccion":
          if (f.direccion && f.direccion[e.valor]) this.voz.decir(f.direccion[e.valor], { clase: "DIRECCION" });
          break;
        case "correccion": {
          if (e.clave === null) { this._mostrar(null); break; }
          const texto = f.correcciones && f.correcciones[e.clave];
          if (!texto) break;
          this._mostrar(texto);
          this.voz.decir(texto, { clase: "CORRECCION" });
          break;
        }
        case "refuerzo": {
          const lista = f.refuerzo || [];
          if (!lista.length) break;
          const texto = lista[e.indice % lista.length];
          this._mostrarRefuerzo(texto);
          this.voz.decir(texto, { clase: "REFUERZO" });
          break;
        }
        default: break;
      }
    }

    _mostrar(texto) { if (this.vista.mostrarCorreccion) this.vista.mostrarCorreccion(texto); }
    _mostrarRefuerzo(texto) { if (this.vista.mostrarRefuerzo) this.vista.mostrarRefuerzo(texto); }
  }

  return Guia;
});
