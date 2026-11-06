/*
 * Vista de la persona mayor (HU-15/HU-16): dibuja cada fase del recorrido en una pantalla grande y simple.
 *
 * Reglas (las verifica tests/test_accesibilidad_paciente.py y axe-core): una sola cosa importante por pantalla, el dato
 * principal en el mayor tamano, como maximo DOS acciones visibles (incluido «Detener») y nada de vocabulario tecnico.
 * No decide nada: recibe del ejecutor el modelo de vista (`vm`) y lo muestra.
 */
(function (raiz) {
  "use strict";

  const ESTADO_CAMARA = {
    sin_persona: "No te veo. Colócate frente a la cámara.",
    validando_postura: "Ponte en la posición de inicio y espera sin moverte.",
    persona_perdida: "Te perdí un momento. Vuelve frente a la cámara.",
    contando: "Sigue así.",
  };
  const AVISO = {
    otro_lado: "Ahora hazlo del otro lado.",
    sin_camara: "No usaremos la cámara en este ejercicio.",
  };

  class VistaPaciente {
    constructor(raiz_) {
      this.raiz = raiz_;
      this.pantallas = [...raiz_.querySelectorAll("[data-pantalla]")];
      this.faseVisible = null;
    }

    _q(sel) { return this.raiz.querySelector(sel); }
    _texto(sel, texto) { const el = this._q(sel); if (el) el.textContent = texto; }
    _mostrar(el, visible) { if (el) el.hidden = !visible; }

    /** Muestra solo la pantalla de la fase y rellena sus datos. */
    render(vm) {
      const pantalla = this._pantallaDe(vm);
      this.pantallas.forEach((p) => { p.hidden = p.dataset.pantalla !== pantalla; });
      const p = vm.paso;
      const lugar = p ? `Ejercicio ${vm.numero} de ${vm.total}` : "";
      this._texto("[data-campo=encabezado]", vm.fase === "terminada" || vm.fase === "detenida" ? "" : lugar);

      if (p) {
        this._q('[data-pantalla="presentando"]') && this._rellenarPresentacion(vm, p);
        this._rellenarEjecucion(vm, p);
        this._texto('[data-campo=nombre-descanso]', vm.siguiente ? vm.siguiente.nombre : (p ? "el mismo ejercicio otra vez" : ""));
      }
      if (vm.fase === "descansando") {
        this._texto("[data-campo=segundos-descanso]", String(vm.segundosDescanso ?? 0));
        const extender = this._q("[data-accion=mas-tiempo]");
        this._mostrar(extender, vm.puedeExtender);
      }
      if (vm.fase === "terminada") {
        this._texto("[data-campo=hechos]", `Hiciste ${vm.ejerciciosCompletos} ${vm.ejerciciosCompletos === 1 ? "ejercicio" : "ejercicios"}.`);
      }
      this._enfocar(pantalla);
    }

    _pantallaDe(vm) {
      return vm.fase === "inicial" ? "presentando" : vm.fase;
    }

    _rellenarPresentacion(vm, p) {
      this._texto("[data-campo=nombre]", p.nombre);
      this._texto("[data-campo=dosis]", p.dosis_texto);
      const detalles = [p.apoyo_texto, p.tobillera_kg ? `Pesa de tobillo: ${p.tobillera_kg} kg` : null].filter(Boolean);
      this._texto("[data-campo=detalles]", detalles.join(" · "));
      this._mostrar(this._q("[data-campo=detalles]"), detalles.length > 0);
      this._texto("[data-campo=aviso]", AVISO[vm.aviso] || "");
      this._mostrar(this._q("[data-campo=aviso]"), Boolean(AVISO[vm.aviso]));
      const lista = this._q("[data-campo=instrucciones]");
      if (lista) {
        lista.replaceChildren(...(p.instrucciones || []).map((t) => { const li = document.createElement("li"); li.textContent = t; return li; }));
      }
      const video = this._q("[data-campo=video]");
      if (video && p.video && video.getAttribute("src") !== p.video) video.setAttribute("src", p.video);
    }

    _rellenarEjecucion(vm, p) {
      const tipo = vm.sinCamara ? "declarado" : p.tipo;
      this._texto("[data-campo=serie]", p.series > 1 ? `Serie ${vm.serie} de ${p.series}` : "");
      this._mostrar(this._q("[data-bloque=camara]"), tipo === "camara");
      this._mostrar(this._q("[data-bloque=tiempo]"), tipo === "tiempo");
      this._mostrar(this._q("[data-bloque=declarado]"), tipo === "declarado");
      this._mostrar(this._q("[data-accion=termine]"), tipo === "declarado");
      if (tipo === "camara") this._texto("[data-campo=conteo]", `${vm.conteo} de ${vm.objetivo}`);
      if (tipo === "tiempo") this._texto("[data-campo=segundos-tiempo]", String(vm.segundosTiempo ?? 0));
      if (tipo === "declarado") {
        this._texto("[data-campo=dosis-ejecucion]", p.dosis_texto);
        this._texto("[data-campo=aviso-ejecucion]", AVISO[vm.aviso] || "");
      }
    }

    /** Estado de la persona frente a la camara, en palabras simples (no muestra angulos ni alertas tecnicas). */
    alCuadro(datos) {
      const frase = ESTADO_CAMARA[datos.estado_sesion] || (datos.detectado === false ? ESTADO_CAMARA.sin_persona : "");
      this._texto("[data-campo=estado-camara]", frase);
    }

    // Guia (HU-19, HU-20): una sola correccion a la vez y un refuerzo que se borra solo. Todo lo que se dice queda escrito.
    mostrarCorreccion(texto) {
      const el = this._q("[data-campo=correccion]");
      if (!el) return;
      el.textContent = texto || "";
      el.hidden = !texto;
    }

    mostrarRefuerzo(texto) {
      const el = this._q("[data-campo=refuerzo]");
      if (!el) return;
      el.textContent = texto;
      el.hidden = false;
      clearTimeout(this._tRefuerzo);
      this._tRefuerzo = setTimeout(() => { el.hidden = true; }, 8000);
    }

    // HU-28: la conexion de casa no da para mas; se avisa en simple, sin cortar nada.
    alConexion(lenta) {
      const el = this._q("[data-campo=conexion]");
      if (el) el.hidden = !lenta;
    }

    error(texto) {
      const el = this._q("[data-campo=error]");
      if (!el) return;
      el.textContent = texto;
      el.hidden = false;
    }

    alTerminar(vm) { this.render({ ...vm, fase: "terminada" }); }
    alDetener(vm) { this.render({ ...vm, fase: "detenida" }); }

    // Al cambiar de pantalla el foco va a su titulo: quien usa lector de pantalla oye de que trata la nueva.
    _enfocar(pantalla) {
      if (this.faseVisible === pantalla) return;
      this.faseVisible = pantalla;
      const titulo = this._q(`[data-pantalla="${pantalla}"] [data-titulo]`);
      if (titulo) titulo.focus({ preventScroll: true });
    }
  }

  raiz.Kinemira = raiz.Kinemira || {};
  raiz.Kinemira.VistaPaciente = VistaPaciente;
})(self);
