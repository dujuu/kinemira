/*
 * Transporte de la cámara: captura en el navegador y envío de cuadros al backend por WebSocket.
 *
 * Es lo que comparten la pantalla del kinesiólogo (camara.js) y la de la persona mayor (paciente/):
 * quién pide la cámara, cómo se arma y se corta la conexión, y el bucle de envío. NO dibuja nada ni
 * sabe de pantallas: avisa lo que pasa con funciones («hooks») y cada pantalla decide qué mostrar.
 *
 * ARQUITECTURA (heredada de camara.js, sin cambios de comportamiento): getUserMedia() da la cámara sin
 * que el servidor toque hardware; cada cuadro se dibuja en un <canvas> oculto, se codifica a JPEG
 * binario (Blob, no base64) y se envía por Socket.IO. El siguiente cuadro sale apenas llega la respuesta
 * del anterior (con un piso de tiempo), así la tasa se adapta sola a lo que el backend y la red sostienen.
 *
 * Se carga como script clásico (queda en window.Kinemira.Transporte) y como módulo de Node para las
 * pruebas (`node --test`).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Transporte = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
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

  class Transporte {
    /**
     * @param {object} opciones
     *   video, canvas      elementos del DOM (el canvas es el buffer oculto del que sale el JPEG)
     *   io                 fábrica de Socket.IO (por defecto window.io)
     *   dispositivos       navigator.mediaDevices (por defecto el del navegador)
     *   payloadIniciar     () => objeto que se envía en «iniciar_sesion» (se evalúa en cada conexión)
     *   fpsMax, calidadJpeg
     *   hooks              onCamaraPerdida, onConectado, onSesionLista, onErrorSesion, onErrorFrame,
     *                      onFrame(datos, meta), onDesconexion, onReconectando
     */
    constructor(opciones) {
      this.video = opciones.video;
      this.canvas = opciones.canvas;
      this.ctx = this.canvas.getContext("2d");
      this.io = opciones.io || (typeof io !== "undefined" ? io : null);
      this.dispositivos = opciones.dispositivos || null;   // navigator.mediaDevices (se inyecta en las pruebas)
      this.payloadIniciar = opciones.payloadIniciar || (() => ({}));
      this.fpsMax = opciones.fpsMax || 24;
      this.calidadJpeg = opciones.calidadJpeg ?? 0.7;
      this.hooks = opciones.hooks || {};
      this.stream = null;
      this.socket = null;
      this._temporizador = null;
      this._enviando = false;
      this._ultimoEnvioTs = 0;
      this._cicloInicioMs = 0;
      this._bytesEnvio = 0;
      this._pausado = true;      // no se envían cuadros hasta que el servidor confirma la sesión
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

    // ------------------------------------------------------------------ cámara
    /** Pide la cámara y la deja reproduciéndose. Devuelve los ajustes que negoció (ancho, alto, fps). */
    async abrirCamara({ deviceId } = {}) {
      if (this.stream) return this.ajustesCamara();
      const restricciones = { ...RESTRICCIONES_POR_DEFECTO };
      if (deviceId) restricciones.deviceId = { exact: deviceId };
      this.stream = await (this.dispositivos || navigator.mediaDevices).getUserMedia({ video: restricciones });   // el error lo trata quien llama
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
      const socket = this.io({ forceNew: true });
      this.socket = socket;
      socket.on("connect", () => {
        // Se re-emite en cada reconexión (Socket.IO reconecta solo ante un corte breve): el backend crea una
        // sesión de ejercicio nueva y el contador reinicia.
        this._aviso("onConectado");
        socket.emit("iniciar_sesion", this.payloadIniciar());
      });
      socket.on("sesion_lista", (datos) => {
        this._aviso("onSesionLista", datos);
        // Puede llegar más de una vez (reconexión): programar() limpia el envío pendiente, así que nunca
        // corre más de una cadena de envíos.
        this._pausado = false;
        this._programar(0);
      });
      socket.on("error_sesion", (datos) => this._aviso("onErrorSesion", datos));
      // Error de un cuadro puntual (el backend lo descarta): hay que reanudar el envío o la sesión queda
      // congelada, porque `_enviando` solo se limpia al recibir «frame_procesado».
      socket.on("error_frame", (datos) => {
        this._aviso("onErrorFrame", datos);
        this._enviando = false;
        this._programar(Math.max(0, this.intervaloMinimoMs - (performance.now() - this._ultimoEnvioTs)));
      });
      socket.on("frame_procesado", (datos) => {
        this._enviando = false;
        const llegada = performance.now();
        this._aviso("onFrame", datos, {
          llegada,
          capturaMs: this._ultimoEnvioTs - this._cicloInicioMs,
          cicloMs: llegada - this._cicloInicioMs,
          bytesSubida: this._bytesEnvio,
          inicioCicloMs: this._cicloInicioMs,
        });
        if (this._pausado) return;
        this._programar(Math.max(0, this.intervaloMinimoMs - (performance.now() - this._ultimoEnvioTs)));
      });
      socket.on("disconnect", () => {
        this._cancelarTemporizador();
        this._aviso("onDesconexion");
      });
      socket.on("reconnect_attempt", () => this._aviso("onReconectando"));
      return socket;
    }

    /** Empieza otra sesión de ejercicio en la MISMA conexión (p. ej. la serie siguiente): el servidor guarda la
     *  anterior y abre una nueva. Los cuadros se detienen hasta que confirme («sesion_lista»). */
    iniciarSesion() {
      if (!this.conectado) return false;
      this._pausar();
      this.socket.emit("iniciar_sesion", this.payloadIniciar());
      return true;
    }

    emitir(evento, datos) {
      if (this.conectado) this.socket.emit(evento, datos);
    }

    /** Pide al servidor que guarde y cierre la sesión de ejercicio; espera su acuse (máx. 2 s) sin cortar la
     *  conexión. Resuelve con `{ error, respuesta }`; si no hay conexión, con `{ error: sin_conexion }`. */
    finalizarSesion() {
      this._pausar();
      if (!this.conectado) return Promise.resolve({ error: new Error("sin_conexion"), respuesta: null });
      return new Promise((resolver) => {
        this.socket.timeout(ESPERA_ACUSE_MS).emit("finalizar_sesion", (error, respuesta) => {
          resolver({ error: error || null, respuesta: respuesta || null });
        });
      });
    }

    cerrarConexion() {
      this._cancelarTemporizador();
      if (this.socket) {
        // `off()` antes de desconectar: si no, el «disconnect» de la propia desconexión dispara los hooks de la
        // sesión que se está cerrando (p. ej. pisa el «Detenido» con «Desconectado»).
        this.socket.off();
        this.socket.disconnect();
        this.socket = null;
      }
      this._enviando = false;
      this._cicloInicioMs = 0;
      this._pausado = true;
    }

    /** Corta todo (conexión y cámara) y deja el transporte listo para un arranque limpio. */
    cerrarTodo() {
      this.cerrarConexion();
      this.cerrarCamara();
    }

    // ------------------------------------------------------------- bucle de envío
    _pausar() {
      this._pausado = true;
      this._cancelarTemporizador();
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
      if (this._enviando || this._pausado || !this.conectado) return;
      this._cicloInicioMs = performance.now();
      this.ctx.drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height);
      this._enviando = true;
      // `toBlob` es asíncrono (no bloquea el hilo principal mientras comprime) y el Blob se manda tal cual,
      // sin pasar por base64. `_enviando` ya quedó en true para no reencolar mientras se codifica.
      this.canvas.toBlob((blob) => {
        if (!blob || !this.conectado || this._pausado) {
          this._enviando = false;
          return;
        }
        this._ultimoEnvioTs = performance.now();
        this._bytesEnvio = blob.size;
        this.socket.emit("frame", blob);
      }, "image/jpeg", this.calidadJpeg);
    }
  }

  return Transporte;
});
