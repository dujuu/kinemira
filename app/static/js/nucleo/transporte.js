/*
 * Transporte de la cámara: captura en el navegador y envío de cuadros al backend por WebSocket.
 *
 * Es lo que comparten la pantalla del kinesiólogo (front/src/evaluacion.js) y la de la persona mayor (paciente/):
 * quién pide la cámara, cómo se arma y se corta la conexión, y el bucle de envío. NO dibuja nada ni
 * sabe de pantallas: avisa lo que pasa con funciones («hooks») y cada pantalla decide qué mostrar.
 *
 * ARQUITECTURA (heredada de la antigua camara.js): getUserMedia() da la cámara sin que el servidor toque hardware;
 * cada cuadro se dibuja en un <canvas> oculto, se codifica a JPEG binario (Blob, no base64) y se envía por
 * Socket.IO. HU-28: pueden ir 1 a 3 cuadros en vuelo a la vez y la calidad del JPEG baja o sube según la
 * conexión medida en vivo (nucleo/adaptacion.js); sin adaptación (`adaptar: false`) es un cuadro a la vez, el
 * siguiente sale apenas llega la respuesta del anterior. El motor de visión no se entera.
 *
 * VIDEO DEL EJERCICIO: si la pantalla le da una `grabacion` ({crear, subir}, ver nucleo/grabador.js) y el servidor manda un ticket
 * en «sesion_lista», graba el MISMO flujo de la cámara (por su cuenta: los cuadros del análisis no se tocan) mientras dura la
 * sesión de ejercicio, la pausa junto con pausarEnvio() y, al cerrar la sesión, la sube con su ticket. Nada de eso puede cortar ni
 * demorar el ejercicio: cada paso va en su propio try/catch, la subida corre aparte (nadie la espera) y cualquier falla solo deja una
 * línea en la consola.
 *
 * Se carga como script clásico (queda en window.Kinemira.Transporte) y como módulo de Node para las
 * pruebas (`node --test`).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica(require("./adaptacion.js"));
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Transporte = fabrica(raiz.Kinemira.Adaptacion);
  }
})(typeof self !== "undefined" ? self : this, function (modAdaptacion) {
  "use strict";

  // Valores «ideal» (no «exact»): cualquier cámara elige el modo soportado más cercano. Se pide frameRate
  // porque algunas cámaras USB eligen por defecto su modo de mayor resolución, que suele traer menos fps;
  // el backend igual reduce el cuadro (ver _ANCHO_MAX_PROCESAMIENTO en app/socket_events.py).
  const RESTRICCIONES_POR_DEFECTO = {
    width: { ideal: 640 },
    height: { ideal: 480 },
    frameRate: { ideal: 30 },
  };
  const ESPERA_ACUSE_MS = 2000;
  const ESPERA_SESION_LISTA_MS = 20000;     // el servidor debe confirmar «sesion_lista» en este tiempo; si no, se avisa (onSesionSinRespuesta)

  class Transporte {
    /**
     * @param {object} opciones
     *   video, canvas      elementos del DOM (el canvas es el buffer oculto del que sale el JPEG)
     *   io                 fábrica de Socket.IO (por defecto window.io)
     *   dispositivos       navigator.mediaDevices (por defecto el del navegador)
     *   payloadIniciar     () => objeto que se envía en «iniciar_sesion» (se evalúa en cada conexión)
     *   fpsMax, calidadJpeg, adaptar (false = un cuadro a la vez y calidad fija), adaptacion (opciones de Adaptacion)
     *   grabacion          { crear(maxSegundos) -> grabador, subir({ticket, blob, mime, duracion}) -> Promise } (Grabador.paraTransporte);
     *                      sin ella no se graba nada
     *   hooks              onCamaraPerdida, onConectado, onSesionLista, onErrorSesion, onErrorFrame,
     *                      onFrame(datos, meta), onDesconexion(motivo), onReconectando, onReconectado, onErrorConexion(error), onConexionLenta(bool), onGrabando(bool), onSesionSinRespuesta
     */
    constructor(opciones) {
      this.video = opciones.video;
      this.canvas = opciones.canvas;
      this.ctx = this.canvas.getContext("2d");
      this.io = opciones.io || (typeof io !== "undefined" ? io : null);
      this.opcionesIo = opciones.opcionesIo || {};      // p. ej. {query: {zona: "paciente"}}: qué cookie de sesión lee el servidor (app/zonas.py)
      this.dispositivos = opciones.dispositivos || null;   // navigator.mediaDevices (se inyecta en las pruebas)
      this.payloadIniciar = opciones.payloadIniciar || (() => ({}));
      this.fpsMax = opciones.fpsMax || 24;
      this.calidadJpeg = opciones.calidadJpeg ?? 0.7;
      this.hooks = opciones.hooks || {};
      this.grabacion = opciones.grabacion || null;
      this.esperaSesionMs = opciones.esperaSesionMs ?? ESPERA_SESION_LISTA_MS;
      this._esperaLista = null;  // temporizador de la confirmación del servidor
      this._yaConecto = false;   // la conexión ya estuvo arriba alguna vez: un «connect» posterior es una reconexión
      this._grabando = null;     // { grabador, ticket } de la serie que se está grabando
      this.stream = null;
      this.socket = null;
      this._temporizador = null;
      this.adaptacion = opciones.adaptar === false || !modAdaptacion ? null : new modAdaptacion.Adaptacion(opciones.adaptacion);
      this.enVueloMax = this.adaptacion ? this.adaptacion.enVuelo : 1;
      this._vuelo = [];          // cuadros enviados que aún no tienen respuesta: { inicio, enviado, bytes }
      this._descartar = 0;       // respuestas de la sesión anterior que aún pueden llegar y no se deben usar
      this._codificando = false;
      this._lenta = false;
      this._ultimoEnvioTs = 0;
      this._pausado = true;      // no se envían cuadros hasta que el servidor confirma la sesión
      this._pausaPersona = false; // pausa pedida desde fuera (pausarEnvio): independiente de _pausado, la sesión sigue abierta
      this._cierres = 0;         // cuántas veces se soltó la cámara: si cambia mientras el navegador pedía el permiso, esa cámara ya no la quiere nadie
    }

    get intervaloMinimoMs() {
      return 1000 / this.fpsMax;
    }

    get conectado() {
      return Boolean(this.socket && this.socket.connected);
    }

    _aviso(nombre, ...args) {
      const f = this.hooks[nombre];
      if (typeof f === "function") f(...args);
    }

    // Si el servidor no confirma la sesión (se cayó el motor, está trabado o la conexión murió sin avisar), la pantalla no puede quedarse
    // esperando para siempre con la cámara prendida y sin decir nada: pasado el plazo se avisa y la pantalla decide qué hacer.
    _esperarSesionLista() {
      this._cancelarEsperaLista();
      this._esperaLista = setTimeout(() => { this._esperaLista = null; this._aviso("onSesionSinRespuesta"); }, this.esperaSesionMs);
    }

    _cancelarEsperaLista() {
      if (this._esperaLista) { clearTimeout(this._esperaLista); this._esperaLista = null; }
    }

    // ------------------------------------------------------------------ grabación del video
    // Lo que sale mal aquí se queda en la consola: grabar es un extra y el ejercicio no depende de él.
    _registrarFalla(contexto, error) {
      try { if (typeof console !== "undefined") console.warn(`Kinemira, grabación del ejercicio (${contexto}):`, error && error.message ? error.message : error); } catch (e) { /* nada */ }
    }

    /** Empieza a grabar la serie que el servidor acaba de abrir, si mandó un ticket y el navegador sabe grabar. */
    _abrirGrabacion(datos) {
      this._cerrarGrabacion();                  // si quedaba una (reconexión, serie nueva), se sube con SU ticket antes de empezar otra
      const concedida = datos && datos.grabacion;
      if (!this.grabacion || !concedida || !concedida.ticket || !this.stream) return;
      try {
        const grabador = this.grabacion.crear(concedida.max_segundos, () => this._grabacionCortada(grabador));
        if (!grabador || !grabador.iniciar(this.stream)) return;
        this._grabando = { grabador, ticket: concedida.ticket };
        if (this._pausaPersona) grabador.pausar();         // la pausa se pidió antes de que el servidor confirmara
        this._aviso("onGrabando", true);
      } catch (e) {
        this._registrarFalla("empezar", e);
      }
    }

    /** El grabador se cortó solo (llegó a su máximo): la pantalla deja de decir que graba. Lo grabado se sube al cerrar la serie, como siempre. */
    _grabacionCortada(grabador) {
      if (!this._grabando || this._grabando.grabador !== grabador) return;       // ya era de otra serie
      try { this._aviso("onGrabando", false); } catch (e) { this._registrarFalla("avisar", e); }
    }

    /** Detiene la grabación en curso y sube lo grabado en segundo plano (nadie espera la subida). Inocua si no hay nada grabándose. */
    _cerrarGrabacion() {
      const actual = this._grabando;
      if (!actual) return;
      this._grabando = null;
      try { this._aviso("onGrabando", false); } catch (e) { this._registrarFalla("avisar", e); }
      let cierre;
      try { cierre = Promise.resolve(actual.grabador.detener()); } catch (e) { cierre = Promise.reject(e); }
      cierre
        .then((grabado) => (grabado ? this.grabacion.subir({ ticket: actual.ticket, blob: grabado.blob, mime: grabado.mime, duracion: grabado.duracion }) : null))
        .catch((e) => this._registrarFalla("subir", e));
    }

    _pausarGrabacion(pausar) {
      if (!this._grabando) return;
      try {
        if (pausar) this._grabando.grabador.pausar(); else this._grabando.grabador.reanudar();
      } catch (e) { this._registrarFalla("pausar", e); }
    }

    // ------------------------------------------------------------------ cámara
    /** Pide la cámara y la deja reproduciéndose. Devuelve los ajustes que negoció (ancho, alto, fps). */
    async abrirCamara({ deviceId } = {}) {
      if (this.stream) return this.ajustesCamara();
      const restricciones = { ...RESTRICCIONES_POR_DEFECTO };
      if (deviceId) restricciones.deviceId = { exact: deviceId };
      const cierres = this._cierres;
      const flujo = await (this.dispositivos || navigator.mediaDevices).getUserMedia({ video: restricciones });   // el error lo trata quien llama
      if (cierres !== this._cierres || this.stream) {
        // La persona tocó «Detener» (o se cerró la pantalla) mientras el navegador preguntaba por el permiso: la cámara que llega tarde se
        // suelta enseguida, si no se queda prendida (con la luz encendida) sin que nadie la use ni pueda apagarla.
        flujo.getTracks().forEach((track) => track.stop());
        if (this.stream) return this.ajustesCamara();
        const cancelada = new Error("La cámara se pidió y ya no hacía falta.");
        cancelada.name = "AbortError";
        throw cancelada;
      }
      this.stream = flujo;
      // Si la cámara se desconecta en caliente el track muere y los cuadros quedarían congelados sin
      // explicación: se avisa para que la pantalla corte la sesión y lo diga.
      this.stream.getVideoTracks().forEach((track) => {
        track.addEventListener("ended", () => this._aviso("onCamaraPerdida"));
      });
      this.video.srcObject = this.stream;
      await this.video.play();
      this.canvas.width = this.video.videoWidth || 640;
      this.canvas.height = this.video.videoHeight || 480;
      return this.ajustesCamara();
    }

    ajustesCamara() {
      const pista = this.stream && this.stream.getVideoTracks()[0];
      return (pista && pista.getSettings && pista.getSettings()) || {};
    }

    cerrarCamara() {
      this._cierres += 1;
      this._cerrarGrabacion();                  // antes de soltar el flujo: así lo último que se grabó llega completo
      if (this.stream) {
        this.stream.getTracks().forEach((track) => track.stop());
        // Anular la referencia es parte del arreglo: quien llama usa `stream` como guarda de reentrada.
        this.stream = null;
      }
      this.video.srcObject = null;
    }

    // ---------------------------------------------------------------- conexión
    /** Abre la conexión; en cada conexión (también tras una reconexión) envía «iniciar_sesion». */
    conectar() {
      if (this.socket) return this.socket;
      // `forceNew: true` es obligatorio: sin él Socket.IO cachea el Manager por URL, `io()` devuelve el MISMO
      // socket en cada arranque y los handlers se apilan (cada cuadro se procesaría varias veces).
      const socket = this.io({ ...this.opcionesIo, forceNew: true });
      this.socket = socket;
      socket.on("connect", () => {
        // Se re-emite en cada reconexión (Socket.IO reconecta solo ante un corte breve): el backend crea una
        // sesión de ejercicio nueva y el contador reinicia.
        if (this._yaConecto) {
          // Los cuadros que estaban en vuelo al cortarse no se responderán nunca: si se dejaran, `_enviarCuadro` creería que el
          // canal sigue lleno y no mandaría ninguno (la cuenta quedaría congelada sin ningún aviso).
          this._vuelo = [];
          this._descartar = 0;
          this._codificando = false;
          this._aviso("onReconectado");
        }
        this._yaConecto = true;
        this._aviso("onConectado");
        this._emitirIniciarSesion();
      });
      socket.on("sesion_lista", (datos) => {
        this._cancelarEsperaLista();
        this._aviso("onSesionLista", datos);
        // Puede llegar más de una vez (reconexión): programar() limpia el envío pendiente, así que nunca
        // corre más de una cadena de envíos.
        this._pausado = false;
        this._programar(0);
        // Al final y aparte: el envío de cuadros ya arrancó, así que pase lo que pase con la grabación no se nota en el ejercicio.
        this._abrirGrabacion(datos);
      });
      socket.on("error_sesion", (datos) => { this._cancelarEsperaLista(); this._aviso("onErrorSesion", datos); });
      // Error de un cuadro puntual (el backend lo descarta): hay que reanudar el envío o la sesión queda
      // congelada, porque el cuadro en vuelo solo se libera al recibir su respuesta.
      socket.on("error_frame", (datos) => {
        if (this._descartar > 0) { this._descartar -= 1; return; }
        this._aviso("onErrorFrame", datos);
        this._vuelo.shift();
        this._programar(this._retraso());
      });
      socket.on("frame_procesado", (datos) => {
        if (this._descartar > 0) { this._descartar -= 1; return; }     // es de la serie anterior: no cuenta
        const llegada = performance.now();
        const enviado = this._vuelo.shift();
        const inicio = enviado ? enviado.inicio : llegada;
        const meta = {
          llegada,
          capturaMs: enviado ? enviado.enviado - enviado.inicio : 0,
          cicloMs: llegada - inicio,
          bytesSubida: enviado ? enviado.bytes : 0,
          inicioCicloMs: inicio,
        };
        this._adaptar(datos, meta);
        this._aviso("onFrame", datos, meta);
        if (this._pausado) return;
        this._programar(this._retraso());
      });
      socket.on("disconnect", (motivo) => {
        this._cancelarTemporizador();
        this._cancelarEsperaLista();
        this._pausado = true;       // hasta que el servidor confirme la sesión nueva no se manda nada
        this._aviso("onDesconexion", motivo);
        // Socket.IO reconecta solo ante un corte de red, pero NO cuando el servidor cierra la conexión (p. ej. se reinició): hay que pedirlo.
        if (motivo === "io server disconnect" && this.socket === socket) socket.connect();
      });
      // No se pudo (re)conectar: el servidor rechazó la conexión (la sesión venció) o no hay red. Socket.IO sigue intentando solo.
      socket.on("connect_error", (error) => this._aviso("onErrorConexion", error));
      socket.on("reconnect_attempt", () => this._aviso("onReconectando"));
      return socket;
    }

    /** Empieza otra sesión de ejercicio en la MISMA conexión (p. ej. la serie siguiente): el servidor guarda la
     *  anterior y abre una nueva. Los cuadros se detienen hasta que confirme («sesion_lista»). */
    iniciarSesion() {
      if (!this.conectado) return false;
      this._pausar();
      this._cerrarGrabacion();
      this._emitirIniciarSesion();
      return true;
    }

    /** Pide la sesión de ejercicio con lo que diga `payloadIniciar()`. Si devuelve null no hay una serie en curso (p. ej. la conexión
     *  volvió durante el descanso): no se abre ninguna sesión, para que no cuente repeticiones «fantasma» de la serie anterior. */
    _emitirIniciarSesion() {
      const carga = this.payloadIniciar();
      if (carga === null) return;
      this.socket.emit("iniciar_sesion", carga);
      this._esperarSesionLista();
    }

    emitir(evento, datos) {
      if (this.conectado) this.socket.emit(evento, datos);
    }

    /** Pide al servidor que guarde y cierre la sesión de ejercicio; espera su acuse (máx. 2 s) sin cortar la
     *  conexión. Resuelve con `{ error, respuesta }`; si no hay conexión, con `{ error: sin_conexion }`. */
    finalizarSesion() {
      this._pausar();
      this._cerrarGrabacion();                  // el video se sube aparte, sin esperar ni demorar el acuse
      if (!this.conectado) return Promise.resolve({ error: new Error("sin_conexion"), respuesta: null });
      return new Promise((resolver) => {
        this.socket.timeout(ESPERA_ACUSE_MS).emit("finalizar_sesion", (error, respuesta) => {
          resolver({ error: error || null, respuesta: respuesta || null });
        });
      });
    }

    cerrarConexion() {
      this._cancelarTemporizador();
      this._cancelarEsperaLista();
      this._cerrarGrabacion();
      if (this.socket) {
        // `off()` antes de desconectar: si no, el «disconnect» de la propia desconexión dispara los hooks de la
        // sesión que se está cerrando (p. ej. pisa el «Detenido» con «Desconectado»).
        this.socket.off();
        this.socket.disconnect();
        this.socket = null;
      }
      this._vuelo = [];
      this._descartar = 0;
      this._codificando = false;
      this._pausado = true;
      this._pausaPersona = false;
      if (this.adaptacion) {
        this.adaptacion.reiniciar();
        this.calidadJpeg = this.adaptacion.calidad;
        this.enVueloMax = this.adaptacion.enVuelo;
        this._aplicarEscala(this.adaptacion.escala);
      }
      if (this._lenta) { this._lenta = false; this._aviso("onConexionLenta", false); }
    }

    /** Corta todo (conexión y cámara) y deja el transporte listo para un arranque limpio. */
    cerrarTodo() {
      this.cerrarConexion();
      this.cerrarCamara();
    }

    // ------------------------------------------------------------- bucle de envío
    /** Detiene el envío de cuadros SIN cerrar ni reiniciar la sesión del servidor (p. ej. mientras la persona mira
     *  el ejemplo del ejercicio). No toca `_pausado` (el de «esperando sesion_lista»): se deshace con reanudarEnvio(). */
    pausarEnvio() {
      this._pausaPersona = true;
      this._cancelarTemporizador();
      // Igual que _pausar(): lo que está en vuelo se ignora al llegar, para que no se tome por respuesta de lo nuevo.
      this._descartar += this._vuelo.length;
      this._vuelo = [];
      this._pausarGrabacion(true);              // lo que pasa mientras se mira el ejemplo no queda en el video
    }

    /** Retoma el envío tras pausarEnvio(). Si aún se espera «sesion_lista», no sale nada: ese manejador arranca el envío. */
    reanudarEnvio() {
      this._pausaPersona = false;
      this._pausarGrabacion(false);
      // Algunos navegadores (Safari) detienen un <video> que estuvo oculto y no lo vuelven a poner en marcha: los cuadros
      // quedarían congelados tras «Seguir» y no contaría nada, en silencio. Se le pide seguir por si acaso.
      if (this.video && this.video.srcObject && this.video.paused && typeof this.video.play === "function") this.video.play().catch(() => {});
      if (!this._pausado && this.conectado) this._programar(0);
    }

    _pausar() {
      this._pausado = true;
      this._cancelarTemporizador();
      // Lo que aún está en vuelo es de la sesión que se cierra: sus respuestas llegarán después y se ignoran.
      this._descartar += this._vuelo.length;
      this._vuelo = [];
    }

    // Un cuadro más chico pesa menos; el motor reduce todo a 640 de ancho igual, así que el conteo no cambia.
    _aplicarEscala(escala) {
      if (!this.video.videoWidth) return;
      const ancho = Math.round(this.video.videoWidth * escala);
      if (this.canvas.width !== ancho) {
        this.canvas.width = ancho;
        this.canvas.height = Math.round((this.video.videoHeight || 480) * escala);
      }
    }

    _retraso() {
      return Math.max(0, this.intervaloMinimoMs - (performance.now() - this._ultimoEnvioTs));
    }

    // HU-28: ajusta calidad y cuadros en vuelo con lo que se mide en vivo, y avisa si la conexión no da para más.
    _adaptar(datos, meta) {
      if (!this.adaptacion) return;
      const r = this.adaptacion.registrar({ llegadaMs: meta.llegada, cicloMs: meta.cicloMs, backendMs: datos && datos.tiempo_backend_ms });
      this.calidadJpeg = r.calidad;
      this.enVueloMax = r.enVuelo;
      this._aplicarEscala(r.escala);
      if (r.lenta !== this._lenta) {
        this._lenta = r.lenta;
        this._aviso("onConexionLenta", r.lenta);
      }
    }

    _cancelarTemporizador() {
      if (this._temporizador) {
        clearTimeout(this._temporizador);
        this._temporizador = null;
      }
    }

    _programar(retrasoMs) {
      this._cancelarTemporizador();
      this._temporizador = setTimeout(() => this._enviarCuadro(), retrasoMs);
    }

    _enviarCuadro() {
      if (this._codificando || this._pausado || this._pausaPersona || !this.conectado || this._vuelo.length >= this.enVueloMax) return;
      const inicio = performance.now();
      this.ctx.drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height);
      this._codificando = true;
      // `toBlob` es asíncrono (no bloquea el hilo principal mientras comprime) y el Blob se manda tal cual,
      // sin pasar por base64. `_codificando` evita reencolar mientras se codifica.
      this.canvas.toBlob((blob) => {
        this._codificando = false;
        if (!blob || !this.conectado || this._pausado || this._pausaPersona) return;
        const enviado = performance.now();
        this._ultimoEnvioTs = enviado;
        this._vuelo.push({ inicio, enviado, bytes: blob.size });
        this.socket.emit("frame", blob);
        // Con lugar para otro cuadro en vuelo, sale el siguiente sin esperar la respuesta (HU-28).
        if (this._vuelo.length < this.enVueloMax) this._programar(this.intervaloMinimoMs);
      }, "image/jpeg", this.calidadJpeg);
    }
  }

  return Transporte;
});
