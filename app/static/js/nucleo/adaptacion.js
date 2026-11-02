/*
 * Adaptación del envío de cuadros a la conexión (HU-28): decide la calidad del JPEG y cuántos cuadros pueden ir en vuelo a la vez,
 * a partir de lo que se mide EN VIVO. Es pura (recibe cada medición y el reloj), así se prueba sin red.
 *
 * Por qué (docs/medicion_caudal.md, HT-27): el cliente mandaba un cuadro y esperaba su respuesta antes del siguiente, de modo que
 * cada cuadro costaba captura + subida + motor + latencia y con una conexión de casa se caía a 4 cuadros por segundo. Y el motor
 * arma la sesión por NÚMERO de cuadros, no por tiempo: bajar los cuadros por segundo deja el conteo en cero. Por eso la regla es
 *   1. más cuadros en vuelo cuando el límite es la latencia (no el motor),
 *   2. calidad de imagen más baja cuando el límite es la subida, con piso, y si no alcanza, imagen más chica (480 y 320 de
 *      ancho: el motor igual reduce todo a 640 y, en la medición, el conteo se mantuvo con 320),
 *   3. NUNCA reducir los cuadros por segundo a propósito; si aun así se queda por debajo del mínimo, se avisa (degradar con orden).
 * El motor de visión no se toca: solo cambia cómo llega la imagen hasta él.
 *
 * Se carga como script clásico (window.Kinemira.Adaptacion) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Adaptacion = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const DEFECTOS = {
    calidadInicial: 0.7,
    calidadMin: 0.3,          // por debajo de esto el reconocimiento de postura empieza a sufrir
    calidadMax: 0.7,
    pasoBajar: 0.1,
    pasoSubir: 0.05,
    fpsPiso: 10,              // mínimo efectivo: con menos, el motor tarda segundos en armar la sesión
    fpsBueno: 20,             // con tanto se recupera calidad
    escalas: [1, 0.75, 0.5],  // fracciones del ancho original (640 -> 480 -> 320)
    recuperarTrasMs: 6000,    // la conexión debe estar buena este tiempo seguido antes de devolver calidad o tamaño
    enVueloInicial: 2,
    enVueloMax: 3,
    ventanaCuadros: 20,       // cuántas llegadas recientes miden los cuadros por segundo
    minMuestras: 10,
    cadaMs: 2000,             // no se reajusta más seguido que esto (evita oscilar)
    fracMotor: 0.7,           // si el motor es esta fracción del ciclo, el límite es el servidor y no la red
  };

  class Adaptacion {
    constructor(opciones = {}) {
      this.o = { ...DEFECTOS, ...opciones };
      this.reiniciar();
    }

    reiniciar() {
      this.calidad = this.o.calidadInicial;
      this.escala = this.o.escalas[0];
      this.enVuelo = this.o.enVueloInicial;
      this._bueno = null;       // desde cuándo la conexión está buena sin interrupción
      this.lenta = false;
      this._llegadas = [];
      this._ciclos = [];
      this._backend = [];
      this._ultimoAjuste = -Infinity;
    }

    /** Cuadros por segundo efectivos en la ventana reciente (0 si aún no hay datos). */
    get fps() {
      const l = this._llegadas;
      if (l.length < 2) return 0;
      const span = l[l.length - 1] - l[0];
      return span > 0 ? ((l.length - 1) * 1000) / span : 0;
    }

    static _mediana(v) {
      if (!v.length) return 0;
      const s = [...v].sort((a, b) => a - b);
      return s[Math.floor(s.length / 2)];
    }

    /**
     * Anota la respuesta de un cuadro y devuelve el ajuste vigente.
     * @param {{llegadaMs:number, cicloMs:number, backendMs:number}} m
     * @returns {{calidad:number, enVuelo:number, lenta:boolean, cambio:boolean}}
     */
    registrar({ llegadaMs, cicloMs, backendMs }) {
      const n = this.o.ventanaCuadros;
      this._llegadas.push(llegadaMs);
      this._ciclos.push(cicloMs);
      this._backend.push(backendMs || 0);
      for (const v of [this._llegadas, this._ciclos, this._backend]) while (v.length > n) v.shift();

      let cambio = false;
      if (this._llegadas.length >= this.o.minMuestras && llegadaMs - this._ultimoAjuste >= this.o.cadaMs) {
        this._ultimoAjuste = llegadaMs;
        cambio = this._ajustar();
      }
      return { calidad: this.calidad, escala: this.escala, enVuelo: this.enVuelo, lenta: this.lenta, cambio };
    }

    _ajustar() {
      const o = this.o;
      const fps = this.fps;
      const ciclo = Adaptacion._mediana(this._ciclos);
      const motor = Adaptacion._mediana(this._backend);
      const limiteEsElMotor = ciclo > 0 && motor >= o.fracMotor * ciclo;
      const antes = [this.calidad, this.escala, this.enVuelo, this.lenta].join();
      const ahora = this._llegadas[this._llegadas.length - 1];
      if (fps >= o.fpsBueno) { if (this._bueno === null) this._bueno = ahora; } else this._bueno = null;

      if (limiteEsElMotor) {
        // El servidor es el cuello de botella: encolar más cuadros solo agrega retraso a la respuesta.
        this.enVuelo = 1;
      } else if (fps < o.fpsBueno) {
        // Limita la red. Primero más cuadros en vuelo (cuesta latencia, no calidad)...
        if (this.enVuelo < o.enVueloMax) this.enVuelo += 1;
        // ...y si con eso no basta, imagen más liviana: primero menos calidad, después menos tamaño.
        else if (fps < o.fpsBueno * 0.7) {
          if (this.calidad > o.calidadMin) this.calidad = Math.max(o.calidadMin, round(this.calidad - o.pasoBajar));
          else this._cambiarEscala(+1);
        }
      } else if (ahora - this._bueno >= o.recuperarTrasMs) {
        // Sobra conexión desde hace un rato: se devuelve primero el tamaño y después la calidad, de a un paso.
        if (this.escala < this.o.escalas[0]) this._cambiarEscala(-1);
        else if (this.calidad < o.calidadMax) this.calidad = Math.min(o.calidadMax, round(this.calidad + o.pasoSubir));
        this._bueno = ahora;
      }
      if (!limiteEsElMotor && fps >= o.fpsBueno && this.enVuelo > o.enVueloInicial) this.enVuelo = o.enVueloInicial;

      // Aviso (nunca se cortan cuadros a propósito): ya en el piso de calidad y aun así por debajo del mínimo.
      this.lenta = fps < o.fpsPiso && this.calidad <= o.calidadMin + 1e-9 && this.escala <= o.escalas[o.escalas.length - 1]
        && this.enVuelo >= o.enVueloMax;
      return antes !== [this.calidad, this.escala, this.enVuelo, this.lenta].join();
    }

    _cambiarEscala(paso) {
      const i = this.o.escalas.indexOf(this.escala) + paso;
      if (i >= 0 && i < this.o.escalas.length) this.escala = this.o.escalas[i];
    }
  }

  const round = (x) => Math.round(x * 100) / 100;

  return { Adaptacion, DEFECTOS };
});
