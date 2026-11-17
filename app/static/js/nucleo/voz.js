/*
 * Voz del navegador (HU-18, HU-22): habla con la síntesis nativa (Web Speech API), sin servicio externo ni dependencia.
 *
 * El problema no es hablar sino NO hablar de más: a ~20 cuadros por segundo llegan decenas de avisos y la voz va más lenta
 * que el movimiento. Por eso hay una cola corta con prioridad en la que cada mensaje CADUCA (un «baja» dicho 3 segundos
 * tarde estorba), un mensaje nuevo de la misma clase reemplaza al viejo que aún no se dijo, y el número de la repetición
 * interrumpe lo que se esté diciendo (llegar tarde con el número lo vuelve confuso).
 *
 * No decide QUÉ decir (eso es guia/): solo ordena, descarta y habla. Si el navegador no tiene voz, no hace nada y la
 * pantalla sigue funcionando igual. Se carga como script clásico (window.Kinemira.Voz) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Voz = fabrica().Voz;
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // Mayor número = más importante. Solo el CONTEO corta lo que se está diciendo.
  // LECTURA (el ejercicio leído entero, para quien no ve) es lo menos urgente y no caduca mientras espera su turno; ENCUADRE (hacia dónde
  // moverse para quedar frente a la cámara) va antes de que empiece el conteo, así que no compite con él.
  const PRIORIDAD = { LECTURA: 0.5, DIRECCION: 1, ENCUADRE: 1.5, REFUERZO: 2, CORRECCION: 3, CONTEO: 4 };
  // Cuánto vale la pena decir cada cosa después de generada.
  const CADUCA_MS = { LECTURA: 120000, DIRECCION: 1200, ENCUADRE: 4000, REFUERZO: 2500, CORRECCION: 5000, CONTEO: 3000 };
  const MAX_COLA = 3;
  // Se prefiere el español de Chile, luego el latinoamericano, luego cualquier español.
  const IDIOMAS = ["es-CL", "es-419", "es-MX", "es-US", "es-AR", "es-CO", "es-ES"];
  const VELOCIDAD = 0.9;          // algo más lenta que lo normal: pensada para personas mayores
  const GUARDIA_MIN_MS = 4000;    // si el navegador nunca avisa que terminó de hablar, se sigue igual

  class Voz {
    /**
     * @param {object} o  sintetizador (por defecto speechSynthesis), Frase (SpeechSynthesisUtterance), activa, velocidad
     *                    (por defecto VELOCIDAD; más lenta para quien oye con dificultad), ahora (reloj), temporizador {poner, quitar}
     */
    constructor(o = {}) {
      this.sintetizador = o.sintetizador !== undefined ? o.sintetizador : (typeof speechSynthesis !== "undefined" ? speechSynthesis : null);
      this.Frase = o.Frase || (typeof SpeechSynthesisUtterance !== "undefined" ? SpeechSynthesisUtterance : null);
      this.ahora = o.ahora || (() => Date.now());
      this.temporizador = o.temporizador || { poner: (f, ms) => setTimeout(f, ms), quitar: (id) => clearTimeout(id) };
      this._activa = o.activa !== false;
      this._velocidad = o.velocidad || VELOCIDAD;
      this._bloqueada = false;   // el navegador se negó a hablar por falta de un gesto previo de la persona
      this._cola = [];
      this._actual = null;       // {prioridad, id}
      this._id = 0;
      this._guardia = null;
      this._voz = null;
      if (this.soportada && typeof this.sintetizador.addEventListener === "function") {
        this.sintetizador.addEventListener("voiceschanged", () => { this._voz = null; });
      }
    }

    get soportada() { return Boolean(this.sintetizador && this.Frase); }
    get activa() { return this._activa; }
    get hablando() { return this._actual !== null; }
    get pendientes() { return this._cola.length; }
    /** true si el navegador rechazó hablar (aún no hubo un toque o una tecla): hay que reintentar tras el primer gesto. */
    get bloqueada() { return this._bloqueada; }

    /** Enciende o apaga la voz en vivo; al apagarla corta lo que se esté diciendo. */
    activar(valor) {
      this._activa = Boolean(valor);
      if (!this._activa) this.detener();
    }

    /**
     * Los navegadores solo dejan hablar tras un gesto de la persona: se llama desde el primer toque («Empezar»).
     * Dice una frase vacía, que no se oye pero habilita la voz para el resto de la sesión.
     */
    desbloquear() {
      if (!this.soportada) return;
      try { this.sintetizador.speak(new this.Frase("")); this._bloqueada = false; } catch (e) { /* sin voz: la pantalla basta */ }
    }

    /**
     * @param {string} texto
     * @param {{clase: "CONTEO"|"CORRECCION"|"REFUERZO"|"ENCUADRE"|"DIRECCION"|"LECTURA"}} opciones
     * @returns {boolean} true si quedó en cola (falso si la voz está apagada o no hay)
     */
    decir(texto, { clase }) {
      if (!this.soportada || !this._activa || !texto) return false;
      const prioridad = PRIORIDAD[clase];
      if (!prioridad) throw new Error(`clase de voz desconocida: ${clase}`);
      // Un mensaje nuevo de su clase deja obsoleto al que aún no se dijo.
      this._cola = this._cola.filter((m) => m.clase !== clase);
      this._cola.push({ texto, clase, prioridad, hasta: this.ahora() + CADUCA_MS[clase] });
      while (this._cola.length > MAX_COLA) this._cola.splice(this._indiceMenosImportante(), 1);
      if (this._actual && prioridad === PRIORIDAD.CONTEO && this._actual.prioridad < prioridad) {
        this._cortar();                              // el número no espera
      }
      this._avanzar();
      return true;
    }

    /** Calla y vacía la cola (al detener la sesión o apagar la voz). */
    detener() {
      this._cola = [];
      this._cortar();
    }

    // ---------------------------------------------------------------------------------------------- interno
    _indiceMenosImportante() {
      let peor = 0;
      this._cola.forEach((m, i) => { if (m.prioridad < this._cola[peor].prioridad) peor = i; });
      return peor;
    }

    _cortar() {
      this._id += 1;                                 // lo que el navegador avise de la frase cortada ya no cuenta
      this._actual = null;
      this._quitarGuardia();
      if (this.soportada) { try { this.sintetizador.cancel(); } catch (e) { /* nada que cortar */ } }
    }

    _quitarGuardia() {
      if (this._guardia !== null) { this.temporizador.quitar(this._guardia); this._guardia = null; }
    }

    _siguiente() {
      const ahora = this.ahora();
      this._cola = this._cola.filter((m) => m.hasta >= ahora);       // lo que llegó tarde se descarta
      if (!this._cola.length) return null;
      let mejor = 0;
      this._cola.forEach((m, i) => { if (m.prioridad > this._cola[mejor].prioridad) mejor = i; });
      return this._cola.splice(mejor, 1)[0];
    }

    _avanzar() {
      if (this._actual || !this._activa) return;
      const mensaje = this._siguiente();
      if (!mensaje) return;
      const id = ++this._id;
      this._actual = { prioridad: mensaje.prioridad, id };
      const terminar = () => {
        if (!this._actual || this._actual.id !== id) return;
        this._actual = null;
        this._quitarGuardia();
        this._avanzar();
      };
      let frase;
      try {
        frase = new this.Frase(mensaje.texto);
        frase.lang = "es-CL";
        frase.rate = this._velocidad;
        const voz = this._elegirVoz();
        if (voz) { frase.voice = voz; frase.lang = voz.lang; }
        frase.onend = terminar;
        frase.onerror = (evento) => {
          if (evento && evento.error === "not-allowed") this._bloqueada = true;      // sin gesto previo: no es un fallo, es que aún no se puede
          terminar();
        };
        this.sintetizador.speak(frase);
      } catch (e) {
        this._actual = null;
        return;
      }
      this._guardia = this.temporizador.poner(terminar, Math.max(GUARDIA_MIN_MS, mensaje.texto.length * 150));
    }

    _elegirVoz() {
      if (this._voz) return this._voz;
      let voces = [];
      try { voces = this.sintetizador.getVoices ? this.sintetizador.getVoices() : []; } catch (e) { voces = []; }
      const espanolas = voces.filter((v) => /^es(-|_|$)/i.test(v.lang || ""));
      for (const idioma of IDIOMAS) {
        const v = espanolas.find((x) => (x.lang || "").replace("_", "-").toLowerCase() === idioma.toLowerCase());
        if (v) return (this._voz = v);
      }
      return (this._voz = espanolas[0] || null);
    }
  }

  return { Voz, PRIORIDAD, CADUCA_MS, MAX_COLA, VELOCIDAD };
});
