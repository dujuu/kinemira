/*
 * Intérprete de la guía (HU-18, HU-19, HU-20): traduce lo que el motor de visión informa en CADA cuadro (~20 por segundo)
 * a unos pocos EVENTOS que vale la pena decir o mostrar. Es puro: no habla, no dibuja, no usa el reloj propio (recibe la
 * hora en cada llamada), así se prueba con `node --test` sin esperar.
 *
 * No recalcula nada del motor: consume count, direccion_sugerida, movimiento_brusco, alerta_asimetria, errores_forma y
 * repeticion_incompleta tal como llegan. Lo suyo es la CADENCIA:
 *   - la repetición y el cambio de dirección se anuncian una vez, al cambiar;
 *   - una corrección solo aparece si se SOSTIENE (el valor oscila alrededor del umbral) y, una vez mostrada, se mantiene un
 *     mínimo antes de cambiar o de borrarse, y se muestra UNA a la vez, la más importante;
 *   - el refuerzo positivo solo premia repeticiones sin ninguna alerta, y no en todas (si se dispara siempre, deja de significar).
 *
 * Eventos:  {tipo:"repeticion", conteo, buena}   {tipo:"direccion", valor}
 *           {tipo:"correccion", clave|null, repetir}   {tipo:"refuerzo", indice}
 * Se carga como script clásico (window.Kinemira.Interprete) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Interprete = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // De más a menos importante: primero lo que puede lastimar, luego la forma, luego la simetría.
  const CORRECCIONES = ["brusco", "tronco", "cuerpo", "asimetria"];

  const DEFECTOS = {
    sostenerMs: 500,          // una falla debe durar esto para mostrarse (descarta destellos del detector)
    huecoMs: 250,             // ...y un hueco más corto que esto no corta la cuenta (el valor oscila alrededor del umbral)
    mantenerMs: 3000,         // una corrección mostrada no cambia ni se borra antes de esto
    limpiarMs: 1200,          // y se borra solo cuando la falla lleva ausente esto
    repetirMs: 10000,         // si la misma falla sigue, se vuelve a decir cada tanto (no cada cuadro)
    pausaTrasConteoMs: 1500,  // tras el número no se dice la dirección (suele ser la misma de siempre)
    entreDireccionesMs: 800,
    cadaBuenas: 3,            // se felicita una de cada tantas repeticiones buenas seguidas
  };

  /** Fallas activas en este cuadro, de la más a la menos importante. */
  function fallasActivas(d) {
    const activas = new Set();
    if (d.movimiento_brusco) activas.add("brusco");
    for (const e of d.errores_forma || []) {
      if (!e || !e.alerta) continue;
      if (e.nombre === "inclinacion_tronco") activas.add("tronco");
      else if (e.nombre === "alineacion_cuerpo") activas.add("cuerpo");
    }
    if (d.alerta_asimetria) activas.add("asimetria");
    return CORRECCIONES.filter((c) => activas.has(c));
  }

  class Interprete {
    constructor(opciones = {}) {
      this.o = { ...DEFECTOS, ...opciones };
      this.reiniciar();
    }

    /** Empieza de cero (cada serie abre una sesión nueva en el motor y su contador vuelve a 0). */
    reiniciar() {
      this.conteo = 0;
      this.huboAlerta = false;        // alguna alerta de calidad desde la última repetición contada
      this.buenasSeguidas = 0;
      this.indiceRefuerzo = 0;
      this.direccion = null;
      this.tDireccion = -Infinity;
      this.tConteo = -Infinity;
      this.mostrada = null;           // {clave, desde, vista, anunciada}
      this.candidata = null;          // {clave, desde}
    }

    /** @returns {Array<object>} eventos de este cuadro (casi siempre ninguno) */
    procesar(datos, ahora) {
      const eventos = [];
      const contando = datos.estado_sesion === undefined || datos.estado_sesion === "contando";
      if (!datos.detectado || !contando) {
        // Sin persona o validando la postura: no hay nada que corregir ni contar, y lo mostrado ya no aplica.
        this.candidata = null;
        this._limpiarSi(eventos, ahora, true);
        return eventos;
      }
      const fallas = fallasActivas(datos);
      if (fallas.length) this.huboAlerta = true;

      this._repeticion(datos, ahora, eventos);
      this._direccion(datos, ahora, eventos);
      this._correccion(fallas, ahora, eventos);
      return eventos;
    }

    _repeticion(d, ahora, eventos) {
      if (typeof d.count !== "number") return;
      if (d.count < this.conteo) { this.conteo = d.count; return; }       // nueva sesión de motor
      if (d.count === this.conteo) return;
      const buena = !this.huboAlerta && !d.repeticion_incompleta;
      this.conteo = d.count;
      this.tConteo = ahora;
      this.huboAlerta = false;
      eventos.push({ tipo: "repeticion", conteo: d.count, buena });
      if (!buena) { this.buenasSeguidas = 0; return; }
      this.buenasSeguidas += 1;
      if (this.buenasSeguidas >= this.o.cadaBuenas) {
        this.buenasSeguidas = 0;
        eventos.push({ tipo: "refuerzo", indice: this.indiceRefuerzo++ });
      }
    }

    _direccion(d, ahora, eventos) {
      const valor = d.direccion_sugerida || null;
      if (valor === null) { this.direccion = null; return; }
      if (valor === this.direccion) return;
      this.direccion = valor;
      if (ahora - this.tConteo < this.o.pausaTrasConteoMs) return;
      if (ahora - this.tDireccion < this.o.entreDireccionesMs) return;
      this.tDireccion = ahora;
      eventos.push({ tipo: "direccion", valor });
    }

    _correccion(fallas, ahora, eventos) {
      const o = this.o;
      const clave = fallas[0] || null;
      if (clave === null) {
        if (this.candidata && ahora - this.candidata.vista >= o.huecoMs) this.candidata = null;
      } else if (!this.candidata || this.candidata.clave !== clave) {
        this.candidata = { clave, desde: ahora, vista: ahora };
      } else {
        this.candidata.vista = ahora;
      }
      const m = this.mostrada;

      if (m) {
        if (fallas.includes(m.clave)) m.vista = ahora;
        const mantenida = ahora - m.desde >= o.mantenerMs;
        if (clave !== null && clave !== m.clave && !fallas.includes(m.clave) && mantenida && ahora - this.candidata.desde >= o.sostenerMs) {
          this.mostrada = { clave, desde: ahora, vista: ahora, anunciada: ahora };      // cambia a otra falla
          eventos.push({ tipo: "correccion", clave, repetir: false });
        } else if (fallas.includes(m.clave) && ahora - m.anunciada >= o.repetirMs) {
          m.anunciada = ahora;
          eventos.push({ tipo: "correccion", clave: m.clave, repetir: true });
        } else if (!fallas.includes(m.clave) && mantenida && ahora - m.vista >= o.limpiarMs && clave === null) {
          this.mostrada = null;
          eventos.push({ tipo: "correccion", clave: null, repetir: false });
        }
        return;
      }
      if (this.candidata && ahora - this.candidata.desde >= o.sostenerMs && (clave !== null || ahora - this.candidata.vista < o.huecoMs)) {
        const { clave: c } = this.candidata;
        this.mostrada = { clave: c, desde: ahora, vista: ahora, anunciada: ahora };
        eventos.push({ tipo: "correccion", clave: c, repetir: false });
      }
    }

    _limpiarSi(eventos, ahora, forzar) {
      if (this.mostrada && forzar) {
        this.mostrada = null;
        eventos.push({ tipo: "correccion", clave: null, repetir: false });
      }
    }
  }

  return { Interprete, fallasActivas, DEFECTOS, CORRECCIONES };
});
