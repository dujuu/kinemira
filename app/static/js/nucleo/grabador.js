/*
 * Grabador del video del ejercicio: graba la cámara en el navegador (MediaRecorder) y sube UN archivo por serie con el ticket que el
 * servidor entregó en «sesion_lista» (ver app/blueprints/grabaciones.py y app/services/grabaciones.py).
 *
 * Grabar NUNCA puede cortar ni retrasar el ejercicio, así que aquí nada lanza ni se muestra: si el navegador no sabe grabar, si no
 * hay un tipo de video soportado, si MediaRecorder falla o si la subida no llega, lo único que pasa es una línea en la consola. El
 * grabador no toca los cuadros que van al análisis: usa el mismo `MediaStream` que el <video>, por su cuenta.
 *
 * Qué graba: solo video (la cámara se pide sin audio), a un ritmo bajo (BITS_POR_SEGUNDO, el mismo número que
 * app/services/grabaciones.py) y en VP8, que es lo más liviano de codificar en un equipo modesto; Safari graba MP4. La pausa de
 * «Ver ejemplo» pausa también la grabación: lo que pasa mientras la persona mira el ejemplo no queda en el video ni cuenta en su
 * duración. El servidor dice cuántos segundos como máximo (`max_segundos`): al llegar a ese tiempo grabado se corta sola y lo avisa
 * (`alCortar`), para que la pantalla deje de decir que se está grabando; lo ya grabado se sube al terminar la serie.
 *
 * Se carga como script clásico (window.Kinemira.Grabador) y como módulo de Node (pruebas).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Grabador = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // El primero que el navegador sepa grabar. Sin VP9 a propósito: es bastante más pesado de codificar y el equipo ya está atendiendo la cámara.
  const MIMES = ["video/webm;codecs=vp8", "video/webm", "video/mp4"];
  const BITS_POR_SEGUNDO = 600000;
  const MAX_SEGUNDOS = 300;
  const TROZO_MS = 1000;            // el navegador entrega lo grabado cada segundo: no se pierde todo si algo se corta
  const ESPERA_CIERRE_MS = 4000;    // si tras stop() el navegador no avisa, se cierra con lo que ya llegó
  const URL_SUBIDA = "/grabaciones/subir";

  const globalCon = (nombre) => (typeof globalThis !== "undefined" && typeof globalThis[nombre] !== "undefined" ? globalThis[nombre] : null);

  function crearGrabador(o = {}) {
    const Grabadora = o.MediaRecorder !== undefined ? o.MediaRecorder : globalCon("MediaRecorder");
    const FabricaBlob = o.Blob !== undefined ? o.Blob : globalCon("Blob");
    const mimes = o.mimes || MIMES;
    const bitsPorSegundo = o.bitsPorSegundo || BITS_POR_SEGUNDO;
    const maxMs = (o.maxSegundos > 0 ? o.maxSegundos : MAX_SEGUNDOS) * 1000;
    const ahora = o.ahora || (() => Date.now());
    const reloj = o.temporizador || { poner: (f, ms) => setTimeout(f, ms), quitar: (id) => clearTimeout(id) };
    const consola = o.consola !== undefined ? o.consola : (typeof console !== "undefined" ? console : null);
    const alCortar = typeof o.alCortar === "function" ? o.alCortar : null;     // se llama una vez si el máximo lo corta (nunca si lo detienen)

    let estado = "nuevo";           // nuevo | grabando | pausado | cerrando | cerrado
    let grabadora = null;
    let mime = null;
    let trozos = [];
    let acumuladoMs = 0;            // tiempo ya grabado (sin contar pausas)
    let desde = 0;                  // desde cuándo corre el tramo actual
    let duracionMs = 0;             // lo que duró, fijado al terminar
    let corte = null;               // temporizador del máximo
    let guardia = null;             // temporizador del cierre
    let resultado = null;
    let entregado = false;
    let alCerrar = null;
    const cierre = new Promise((resolver) => { alCerrar = resolver; });

    function avisar(texto, error) {
      try { if (consola && consola.warn) consola.warn("Kinemira, grabación del ejercicio: " + texto, error && error.message ? error.message : ""); } catch (e) { /* la consola no puede romper nada */ }
    }

    function quitar(id) { if (id !== null) { try { reloj.quitar(id); } catch (e) { /* ya no importa */ } } }

    function grabado() { return acumuladoMs + (estado === "grabando" ? Math.max(0, ahora() - desde) : 0); }

    function elegirMime() {
      if (!Grabadora || typeof Grabadora.isTypeSupported !== "function") return null;
      for (const candidato of mimes) {
        try { if (Grabadora.isTypeSupported(candidato)) return candidato; } catch (e) { /* ese tipo no: sigue con el siguiente */ }
      }
      return null;
    }

    function armarResultado() {
      const tamano = trozos.reduce((suma, t) => suma + (t && t.size ? t.size : 0), 0);
      if (!FabricaBlob || tamano === 0) return null;
      return { blob: new FabricaBlob(trozos, { type: mime }), mime, duracion: Math.round(duracionMs / 100) / 10 };
    }

    // Todo termina aquí: el navegador avisó «stop», se cumplió la guardia o no se pudo ni pedir el stop.
    function cerrar() {
      if (estado === "cerrado") return;
      if (estado === "grabando" || estado === "pausado") fijarDuracion();
      estado = "cerrado";
      quitar(corte); corte = null;
      quitar(guardia); guardia = null;
      try { resultado = armarResultado(); } catch (e) { avisar("no se pudo armar el archivo", e); resultado = null; }
      trozos = [];
      alCerrar(resultado);
    }

    function fijarDuracion() {
      duracionMs = Math.min(grabado(), maxMs);
      estado = "cerrando";
      quitar(corte); corte = null;
    }

    function pedirStop() {
      try { grabadora.stop(); } catch (e) { avisar("no se pudo detener", e); cerrar(); return; }
      if (estado !== "cerrado") guardia = reloj.poner(cerrar, ESPERA_CIERRE_MS);
    }

    function cortarPorMaximo() {
      corte = null;
      if (estado !== "grabando") return;
      fijarDuracion();
      if (alCortar) { try { alCortar(); } catch (e) { avisar("falló el aviso del corte", e); } }       // ya no graba: `activo` es false
      pedirStop();
    }

    function iniciar(flujo) {
      if (estado !== "nuevo" || !flujo) return false;
      try {
        mime = elegirMime();
        if (!mime) { estado = "cerrado"; alCerrar(null); return false; }
        grabadora = new Grabadora(flujo, { mimeType: mime, videoBitsPerSecond: bitsPorSegundo });
        grabadora.ondataavailable = (e) => { if (e && e.data && e.data.size > 0) trozos.push(e.data); };
        grabadora.onstop = () => cerrar();
        grabadora.onerror = (e) => avisar("el navegador avisó un error", e && e.error);
        grabadora.start(TROZO_MS);
        estado = "grabando";
        desde = ahora();
        corte = reloj.poner(cortarPorMaximo, maxMs);
        return true;
      } catch (e) {
        avisar("no se pudo empezar a grabar", e);
        quitar(corte); corte = null;
        estado = "cerrado";
        alCerrar(null);
        return false;
      }
    }

    function pausar() {
      if (estado !== "grabando") return;
      try {
        grabadora.pause();
        acumuladoMs = grabado();
        estado = "pausado";
        quitar(corte); corte = null;               // en pausa el máximo no corre: cuenta solo lo grabado
      } catch (e) { avisar("no se pudo pausar", e); }
    }

    function reanudar() {
      if (estado !== "pausado") return;
      try {
        grabadora.resume();
        desde = ahora();
        estado = "grabando";
        corte = reloj.poner(cortarPorMaximo, Math.max(0, maxMs - acumuladoMs));
      } catch (e) { avisar("no se pudo reanudar", e); }
    }

    /** Termina y entrega `{blob, mime, duracion}` (o null si no hay nada que subir). Se entrega una sola vez. */
    function detener() {
      if (estado === "grabando" || estado === "pausado") {
        fijarDuracion();
        pedirStop();
      }
      if (estado === "nuevo") { estado = "cerrado"; return Promise.resolve(null); }
      return cierre.then((r) => {
        if (entregado) return null;
        entregado = true;
        return r;
      });
    }

    return { iniciar, pausar, reanudar, detener, get activo() { return estado === "grabando" || estado === "pausado"; } };
  }

  /** Sube el video con su ticket. Resuelve true si el servidor lo guardó (o ya lo tenía) y false ante cualquier otra cosa (también si
   *  la sesión caducó: el servidor contesta con un redirect al login y eso no es «subido»). Nunca lanza. */
  async function subirGrabacion(o = {}) {
    const consola = o.consola !== undefined ? o.consola : (typeof console !== "undefined" ? console : null);
    try {
      const enviar = o.fetch || (typeof fetch === "function" ? (...a) => fetch(...a) : null);
      const Formulario = o.FormData !== undefined ? o.FormData : globalCon("FormData");
      if (!enviar || !Formulario || !o.ticket || !o.blob || !o.blob.size) return false;
      const tipo = String(o.mime || o.blob.type || "").toLowerCase();
      const archivo = o.blob.type === tipo || !tipo || typeof o.blob.slice !== "function" ? o.blob : o.blob.slice(0, o.blob.size, tipo);
      const formulario = new Formulario();
      formulario.append("ticket", o.ticket);
      formulario.append("duracion", o.duracion === undefined || o.duracion === null ? "" : String(o.duracion));
      formulario.append("video", archivo, tipo.split(";")[0].trim() === "video/mp4" ? "grabacion.mp4" : "grabacion.webm");
      // Sin «Content-Type»: el navegador lo pone con el borde del multipart.
      // `redirect: "manual"`: con la sesión caducada el servidor manda un 302 al login y `fetch` lo seguiría hasta recibir un 200 de esa página.
      const r = await enviar(o.url || URL_SUBIDA, { method: "POST", headers: { "X-CSRFToken": o.csrf || "" }, body: formulario, credentials: "same-origin", redirect: "manual" });
      return Boolean(r && r.ok && !r.redirected && r.type !== "opaqueredirect");
    } catch (e) {
      try { if (consola && consola.warn) consola.warn("Kinemira, subida del video: no llegó", e && e.message ? e.message : ""); } catch (e2) { /* nada */ }
      return false;
    }
  }

  /** Lo que el transporte necesita: cómo crear el grabador de una serie y cómo subir lo grabado (con el token de la pantalla). */
  function paraTransporte(o = {}) {
    const { csrf, url, MediaRecorder, fetch: enviar, FormData, ...ajustes } = o;
    const comun = {};
    if (MediaRecorder !== undefined) comun.MediaRecorder = MediaRecorder;
    return {
      crear: (maxSegundos, alCortar) => crearGrabador({ ...ajustes, ...comun, maxSegundos, alCortar }),
      subir: (datos) => subirGrabacion({ ...ajustes, fetch: enviar, FormData, url, csrf, ...datos }),
    };
  }

  return { crearGrabador, subirGrabacion, paraTransporte, MIMES, BITS_POR_SEGUNDO, MAX_SEGUNDOS };
});
