/*
 * Ejecutor del recorrido de una capsula (HU-15 y HU-17).
 *
 * Une tres cosas sin saber de pantallas: la MAQUINA de estados (capsula/maquina.js, pura), el TRANSPORTE de la camara
 * (nucleo/transporte.js) y el SERVIDOR (token de cada serie y registro de las series sin camara). Lo usan igual la
 * pantalla de la persona mayor (modo «autoguiado») y la del kinesiologo (modo «supervisado»); cambia quien llama a
 * sus metodos y que datos muestra su vista.
 *
 * La vista implementa: render(vm), alCuadro(datos) [opcional, datos tecnicos], error(texto), alTerminar(), alDetener() y, si
 * quiere, alInterrumpir(codigo, vm) para cuando la capsula cambio o la sesion se perdio (si falta se usa alDetener), y, si
 * quiere, alIniciarSerie() / alCerrarSerie({logro, ultima}) para la guia (voz, correccion y refuerzo) y alPausar() /
 * alReanudar() para saber cuando el ejercicio en curso se pauso o siguio (p. ej. al mirar el ejemplo) y alGrabar(activo) para
 * avisar a la persona de que el ejercicio se esta grabando (el transporte graba el video; la pausa tambien lo pausa).
 * El modelo (vm) trae ademas `guardando` (en la pantalla final aun se esta guardando), `sinGuardar` (series que el servidor no confirmo) y
 * `porReintentar` (de esas, las que se pueden volver a enviar con reintentarGuardar()).
 * Ojo: alReanudar() NO se llama cuando la pausa se va sola porque la maquina la limpia al detener, al saltar el ejercicio
 * (saltar_paso) o al perder la camara (camara_no_disponible). Por eso la vista debe leer `vm.pausado` en cada render() y no
 * llevar la cuenta de la pausa con alPausar()/alReanudar().
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica(require("./maquina.js"));
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Ejecutor = fabrica(raiz.Kinemira.Maquina);
  }
})(typeof self !== "undefined" ? self : this, function (Maquina) {
  "use strict";

  const { FASE, EFECTO } = Maquina;
  const PERIODO_TICK_MS = 250;
  const SIGUE = "Haz el ejercicio y toca «Terminé» cuando acabes.";
  const MSG_CAMARA = `No pudimos usar la cámara. ${SIGUE}`;
  // Por qué no hubo cámara, dicho en palabras simples: la persona sabe qué hacer (permitirla, cerrar la otra aplicación, usar otro aparato)
  // y, en cualquier caso, puede seguir con el ejercicio. El nombre del error es el que da el navegador (getUserMedia).
  const MSG_CAMARA_POR_CAUSA = {
    NotAllowedError: `No pudimos usar la cámara porque no tenemos permiso. ${SIGUE} Si quieres usarla, permite la cámara en tu navegador y abre tu enlace otra vez.`,
    SecurityError: `No pudimos usar la cámara porque no tenemos permiso. ${SIGUE} Si quieres usarla, permite la cámara en tu navegador y abre tu enlace otra vez.`,
    PermissionDeniedError: `No pudimos usar la cámara porque no tenemos permiso. ${SIGUE} Si quieres usarla, permite la cámara en tu navegador y abre tu enlace otra vez.`,
    NotFoundError: `No encontramos una cámara en este aparato. ${SIGUE}`,
    DevicesNotFoundError: `No encontramos una cámara en este aparato. ${SIGUE}`,
    OverconstrainedError: `Esta cámara no sirve para el ejercicio. ${SIGUE}`,
    NotReadableError: `Otra aplicación está usando la cámara. ${SIGUE} Si quieres usarla aquí, cierra la otra y abre tu enlace otra vez.`,
    TrackStartError: `Otra aplicación está usando la cámara. ${SIGUE} Si quieres usarla aquí, cierra la otra y abre tu enlace otra vez.`,
    AbortError: `Otra aplicación está usando la cámara. ${SIGUE} Si quieres usarla aquí, cierra la otra y abre tu enlace otra vez.`,
    NotSupportedError: `Este navegador no puede usar la cámara. ${SIGUE}`,
    SinSoporte: `Este navegador no puede usar la cámara. ${SIGUE}`,
  };

  /** Texto para la persona según el error que dio el navegador al pedir la cámara (sin cámara en el navegador, es un TypeError). */
  function mensajeDeCamara(error) {
    const nombre = error && error.name;
    if (MSG_CAMARA_POR_CAUSA[nombre]) return MSG_CAMARA_POR_CAUSA[nombre];
    if (nombre === "TypeError" || !error) return MSG_CAMARA_POR_CAUSA.SinSoporte;
    return MSG_CAMARA;
  }
  const MSG_CAMARA_PERDIDA = `Se desconectó la cámara. ${SIGUE}`;
  const MSG_SIN_CONTADOR = `No pudimos conectar la cámara con el contador. ${SIGUE}`;
  const MSG_SIN_INTERNET = `Sigue sin haber internet y no pudimos usar la cámara. ${SIGUE}`;
  const ESPERA_CORTE_MS = 30000;     // cuánto se espera a que vuelva la conexión antes de seguir el ejercicio sin cámara
  // Por qué el servidor no atendió un pedido de la pantalla: la sesión se perdió (venció, se cerró) o la cápsula ya no es la misma
  // (el profesional la quitó o la cambió mientras la persona hacía el ejercicio). En ambos casos seguir no sirve y hay que decírselo.
  async function codigoDeRespuesta(r) {
    if (r.redirected || r.status === 401 || r.status === 403) return "sesion";
    if (r.status === 409) return "capsula";
    if (r.status === 400) {
      try { const datos = await r.json(); if (datos && typeof datos.mensaje === "string") return "capsula"; } catch (e) { /* no es un mensaje nuestro: lo más probable es el CSRF de una sesión perdida */ }
      return "sesion";
    }
    return "otro";
  }
  const MSG_GUARDAR = "No pudimos guardar este ejercicio, pero puedes seguir.";

  const ESPERAS_REINTENTO_MS = [1500, 4000];   // al terminar: cuanto se espera antes de volver a enviar lo que no se pudo guardar
  const ESPERA_SERVIDOR_MS = 10000;            // sin respuesta en este plazo se da por fallado (una red a medias deja el pedido colgado)

  const claveDe = (x) => `${x.paso}/${x.serie}/${x.lado || 1}`;
  const cortaElRecorrido = (e) => Boolean(e) && (e.codigo === "capsula" || e.codigo === "sesion");
  const sePuedeReintentar = (e) => !(cortaElRecorrido(e) || (e && e.codigo === "rechazada"));

  class Ejecutor {
    /**
     * @param {object} o  plan, modo, transporte, vista, urlToken, urlPaso, csrf,
     *                    ahora (por defecto Date.now), fetch (por defecto window.fetch), reloj (setInterval/clearInterval)
     */
    constructor(o) {
      this.modo = o.modo;
      this.transporte = o.transporte;
      this.vista = o.vista;
      this.urlToken = o.urlToken;
      this.urlPaso = o.urlPaso;
      this.csrf = o.csrf;
      this.ahora = o.ahora || (() => Date.now());
      this.fetch = o.fetch || ((...a) => fetch(...a));
      this.reloj = o.reloj || { cada: (f, ms) => setInterval(f, ms), parar: (id) => clearInterval(id) };
      this.estado = Maquina.crear(o.plan);
      this.token = null;              // promesa del token de la serie en curso
      this.sesionAbierta = false;     // hay una sesion de camara abierta en el servidor
      this.camaraLista = false;
      this._ticker = null;
      this._cerrado = false;
      this.esperaCorteMs = o.esperaCorteMs ?? ESPERA_CORTE_MS;
      this.esperasReintentoMs = o.esperasReintentoMs || ESPERAS_REINTENTO_MS;
      this._sinConfirmar = new Map(); // series terminadas que el servidor aun no confirma (ver «guardado»)
      this._guardados = new Set();    // guardados en curso (promesas)
      this._reintento = null;
      this._resuelto = false;         // en la pantalla final: ya se sabe que quedo guardado y que no
      this._avisoGuardar = false;     // el aviso a la vista es «no pudimos guardar»
      this._plazoCorte = null;        // temporizador: la conexion se corto y se espera a que vuelva
      if (this.transporte) {
        this.transporte.payloadIniciar = () => this._payload();
        this.transporte.hooks = this.transporte.hooks || {};
        Object.assign(this.transporte.hooks, {
          onFrame: (datos) => this._alCuadro(datos),
          onConexionLenta: (lenta) => { if (this.vista.alConexion) this.vista.alConexion(lenta); },
          onGrabando: (activo) => { if (this.vista.alGrabar) this.vista.alGrabar(activo); },
          onCamaraPerdida: () => this._camaraNoDisponible(MSG_CAMARA_PERDIDA),
          onErrorSesion: () => this._camaraNoDisponible(MSG_SIN_CONTADOR),
          onDesconexion: () => this._conexionPerdida(),
          onErrorConexion: (error) => { if (error && /no autenticado/i.test(error.message || "")) this._interrumpir("sesion"); },
          onReconectado: () => this._conexionVuelta(),
          onSesionSinRespuesta: () => this._camaraNoDisponible(MSG_SIN_CONTADOR),
        });
      }
    }

    // ------------------------------------------------------------- acciones de la persona (o del profesional)
    empezar() { return this._despachar({ tipo: "empezar" }); }
    comenzar() { return this._despachar({ tipo: "comenzar" }); }
    termine() { return this._despachar({ tipo: "termine" }); }
    masTiempo() { return this._despachar({ tipo: "mas_tiempo" }); }
    saltarVideo() { return this._despachar({ tipo: "saltar_video" }); }
    videoTerminado() { return this._despachar({ tipo: "video_terminado" }); }
    saltarPaso() { return this._despachar({ tipo: "saltar_paso" }); }
    detener() { return this._despachar({ tipo: "detener" }); }

    /** Congela el ejercicio en curso (camara o tiempo): la camara deja de enviar cuadros y la cuenta regresiva se detiene. */
    pausar() { return this._despachar({ tipo: "pausar" }); }
    reanudar() { return this._despachar({ tipo: "reanudar" }); }

    /** Recalcula con el reloj (lo llama el temporizador y tambien al volver a la pestana). */
    tick() { return this._despachar({ tipo: "tick" }); }

    /** Modelo de la pantalla. Los ejercicios completos son solo los que el servidor confirmo. */
    get vm() {
      const sin = this._sinConfirmar;
      const estado = sin.size ? { ...this.estado, completadas: this.estado.completadas.filter((c) => !sin.has(claveDe(c))) } : this.estado;
      const final = estado.fase === FASE.TERMINADA || estado.fase === FASE.DETENIDA;
      return { ...Maquina.vista(estado, this.ahora()), guardando: final && !this._resuelto,
        sinGuardar: [...sin.values()].filter((x) => !x.enCurso).length, porReintentar: this._porReintentar() };
    }

    _avisar(texto, esDeGuardar = false) {
      this._avisoGuardar = esDeGuardar;
      this.vista.error(texto);
    }

    // ------------------------------------------------------------------- motor de eventos
    async _despachar(evento) {
      if (this._cerrado) return;
      const r = Maquina.transicion(this.estado, evento, this.ahora());
      const cambio = r.estado !== this.estado;
      this.estado = r.estado;
      this._ajustarReloj();
      if (cambio || evento.tipo === "tick") this.vista.render(this.vm);
      for (const efecto of r.efectos) await this._efecto(efecto);
    }

    // Solo hay temporizador mientras algo corre contra el reloj (descanso o cuenta regresiva); en pausa la cuenta no corre.
    _ajustarReloj() {
      const f = this.estado.fase;
      const corre = f === FASE.DESCANSANDO || (f === FASE.EJECUTANDO && this.estado.tiempoFin !== null && this.estado.pausadoDesde === null);
      if (corre && this._ticker === null) {
        this._ticker = this.reloj.cada(() => this.tick(), PERIODO_TICK_MS);
      } else if (!corre && this._ticker !== null) {
        this.reloj.parar(this._ticker);
        this._ticker = null;
      }
    }

    async _efecto(efecto) {
      switch (efecto.tipo) {
        case EFECTO.ABRIR_SERIE: return this._abrirSerie(efecto);
        case EFECTO.CERRAR_SERIE: return this._cerrarSerie(efecto);
        case EFECTO.DETENER: return this._detener(efecto);
        case EFECTO.TERMINAR: return this._terminar();
        case EFECTO.PAUSAR:
          this._sincronizarPausa();
          if (this.vista.alPausar) this.vista.alPausar();
          return undefined;
        case EFECTO.REANUDAR:
          this._sincronizarPausa();
          if (this.vista.alReanudar) this.vista.alReanudar();
          return undefined;
        default: return undefined;
      }
    }

    // La maquina quita la pausa sin avisar al detener, saltar o perder la camara: por eso el envio de la camara se iguala
    // al estado (pausadoDesde) y no a los efectos. Solo importa en pasos con camara; los demas no tocan el transporte.
    _sincronizarPausa() {
      if (!this.transporte || !this._usaCamara(this.estado.paso)) return;
      if (this.estado.pausadoDesde !== null) this.transporte.pausarEnvio();
      else this.transporte.reanudarEnvio();
    }

    _paso(i) { return this.estado.plan.pasos[i]; }
    _usaCamara(i) { return this._paso(i).tipo === "camara" && !this.estado.sinCamara[i]; }

    // ------------------------------------------------------------------ servidor
    async _post(url, cuerpo) {
      let plazo = null;
      const vencido = new Promise((_, rechazar) => { plazo = setTimeout(() => rechazar(new Error("sin_respuesta")), ESPERA_SERVIDOR_MS); });
      try {
        return await Promise.race([vencido, this.fetch(url, {
          method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": this.csrf }, body: JSON.stringify(cuerpo),
        })]);
      } finally {
        clearTimeout(plazo);
      }
    }

    async _pedirToken(efecto, sinCamara = false) {
      // `id_item` dice que ejercicio se esta viendo: si la capsula cambio, en esa posicion puede haber otro y el servidor lo rechaza.
      const cuerpo = { indice: efecto.paso, serie: efecto.serie, lado: efecto.lado, id_item: this._paso(efecto.paso).id_item };
      if (sinCamara) cuerpo.sin_camara = true;
      const r = await this._post(this.urlToken, cuerpo);
      if (!r.ok || r.redirected) {
        const error = new Error("token");
        error.codigo = await codigoDeRespuesta(r);
        throw error;
      }
      return (await r.json()).token;
    }

    async _abrirSerie(efecto) {
      this.serieAbierta = efecto;
      if (this._porReintentar()) this._reintentarPendientes();       // quiza ya volvio la red (no demora la serie)
      this._ultimoToken = null;
      const paso = this._paso(efecto.paso);
      if (this.vista.alIniciarSerie) this.vista.alIniciarSerie();
      if (!this._usaCamara(efecto.paso)) {
        // Sin camara (tiempo, declarado, o camara no disponible): el token se usa al terminar la serie.
        this.token = this._pedirToken(efecto, paso.tipo === "camara");
        this.token.catch((e) => this._falloElToken(e));
        return;
      }
      try {
        this.token = this._pedirToken(efecto);
        this._ultimoToken = await this.token;          // el token tiene que estar antes de abrir la sesion de camara
      } catch (e) {
        if (e && e.codigo && e.codigo !== "otro") return this._interrumpir(e.codigo);
        return this._camaraNoDisponible();
      }
      try {
        if (!this.camaraLista) {
          await this.transporte.abrirCamara({});
          this.camaraLista = true;
        }
      } catch (e) {
        return this._camaraNoDisponible(mensajeDeCamara(e));
      }
      if (this._cerrado || this.estado.fase !== FASE.EJECUTANDO) return;
      // Sobre todo: una pausa vencida (la maquina la limpio sin avisar al saltar el ejercicio o al detener, mientras el
      // envio seguia en pausa) no deja congelada la serie nueva. Ademas, una pausa pedida mientras se abria la camara se respeta.
      this._sincronizarPausa();
      // Antes de pedir la sesion: el payload se arma en ese momento y, sin serie abierta, no se abre ninguna (ver _payload).
      this.sesionAbierta = true;
      if (this.transporte.socket) this.transporte.iniciarSesion();
      else this.transporte.conectar();
    }

    _payload() {
      if (!this.sesionAbierta) return null;      // la conexion volvio entre series (descanso): no hay nada que abrir
      return { token: this._ultimoToken, tipo_ejercicio: this._paso(this.estado.paso).tipo_evaluacion, usar_filtro: true, modo_overlay: true };
    }

    // Se corto internet con una serie de camara en curso: se avisa de inmediato y se espera un rato a que vuelva (Socket.IO reconecta
    // solo y abre la sesion de nuevo). Si no vuelve, la persona no se queda mirando una cuenta congelada: sigue sin camara.
    _conexionPerdida() {
      if (this._cerrado || !this.sesionAbierta) return;
      if (this.vista.alCorte) this.vista.alCorte("cortada");
      clearTimeout(this._plazoCorte);
      this._plazoCorte = setTimeout(() => this._camaraNoDisponible(MSG_SIN_INTERNET), this.esperaCorteMs);
    }

    _conexionVuelta() {
      clearTimeout(this._plazoCorte);
      this._plazoCorte = null;
      if (this._cerrado || !this.sesionAbierta) return;
      this._despachar({ tipo: "reiniciar_conteo" });        // el servidor cuenta desde cero en la sesion nueva
      if (this.vista.alCorte) this.vista.alCorte("vuelta");
    }

    async _camaraNoDisponible(mensaje = MSG_CAMARA) {
      if (this._cerrado || this.estado.fase !== FASE.EJECUTANDO || !this._usaCamara(this.estado.paso)) return;
      clearTimeout(this._plazoCorte);
      this._avisar(mensaje);
      if (this.vista.alCorte) this.vista.alCorte("");
      if (this.sesionAbierta) { this.sesionAbierta = false; this.transporte.cerrarConexion(); }
      // Si la cámara llegó a abrirse y falló después (no reproduce, se desconectó), se suelta: no debe quedar encendida sin servir.
      this.camaraLista = false;
      if (this.transporte.cerrarCamara) this.transporte.cerrarCamara();
      await this._despachar({ tipo: "camara_no_disponible" });
      // Sin avisar si este pedido falla (p. ej. no hay internet): ya se explico por que no hay camara, y el token se vuelve a pedir
      // al terminar la serie (ver _enviar), cuando quizá ya haya red; solo si ahí también falla se dice que no se guardó.
      this.token = this._pedirToken(this.serieAbierta, true);
      this.token.catch(() => {});
      this.vista.render(this.vm);
    }

    _alCuadro(datos) {
      if (this.vista.alCuadro) this.vista.alCuadro(datos);
      if (this.estado.fase === FASE.EJECUTANDO && this._usaCamara(this.estado.paso) && typeof datos.count === "number") {
        this._despachar({ tipo: "cuadro", conteo: datos.count });
      }
    }

    _falloElToken(error) {
      if (error && (error.codigo === "capsula" || error.codigo === "sesion")) this._interrumpir(error.codigo);
      else this._avisar(MSG_GUARDAR, true);
    }

    /** El servidor dice que la cápsula cambió o que la sesión se perdió: se corta el recorrido y la pantalla lo explica (alInterrumpir). */
    async _interrumpir(codigo) {
      if (this._cerrado || this._interrupcion) return;
      this._interrupcion = codigo;
      await this._despachar({ tipo: "detener" });
    }

    // ------------------------------------------------------------------ guardado
    // Una serie se da por hecha solo cuando el servidor lo confirma. Mientras tanto queda en `_sinConfirmar`; si fallo la red se vuelve a
    // enviar (al empezar la serie siguiente, al final y cuando la persona lo pide). Reenviar es seguro: el servidor reconoce el token y no
    // guarda dos veces. Lo que midio la camara vive en el servidor y no se puede reenviar: solo se dice que no quedo confirmado.
    async _enviar(entrada) {
      if (!entrada.token) entrada.token = await this._pedirToken(entrada.efecto, entrada.sinCamara);
      const r = await this._post(this.urlPaso, { token: entrada.token });
      if (r.ok && !r.redirected) return ((await r.json()) || {}).logro || null;
      const error = new Error("paso");
      if (r.redirected || r.status === 401 || r.status === 403) {
        error.codigo = "sesion";
      } else if (r.status === 400) {
        const datos = await Promise.resolve().then(() => r.json()).catch(() => null);
        if (!datos) error.codigo = "sesion";                                    // sin mensaje nuestro: el CSRF de una sesion perdida
        else error.codigo = datos.codigo === "muy_corto" ? "espera" : "rechazada";
      } else {
        error.codigo = "otro";
      }
      throw error;
    }

    _porReintentar() { return [...this._sinConfirmar.values()].filter((x) => x.reintentable && !x.enCurso).length; }

    _reintentarPendientes() {
      if (!this._reintento) this._reintento = this._recorrerPendientes().finally(() => { this._reintento = null; });
      return this._reintento;
    }

    async _recorrerPendientes() {
      for (const [clave, entrada] of [...this._sinConfirmar]) {
        if (entrada.enCurso || !entrada.reintentable) continue;
        try {
          await this._enviar(entrada);
          this._sinConfirmar.delete(clave);
        } catch (e) {
          entrada.reintentable = sePuedeReintentar(e);
          if (!e || !e.codigo) break;                                           // ni siquiera respondio: no hay red, las demas tampoco
        }
      }
      if (this._avisoGuardar && this._sinConfirmar.size === 0) this._avisar("");
    }

    /** Antes de la pantalla final: espera lo que se esta guardando y reintenta un par de veces lo que fallo. */
    async _asegurarGuardado() {
      await Promise.all([...this._guardados]);
      await this._reintentarPendientes();
      for (const ms of this.esperasReintentoMs) {
        if (!this._porReintentar() || this._interrupcion === "sesion") break;
        await new Promise((seguir) => setTimeout(seguir, ms));
        await this._reintentarPendientes();
      }
      this._resuelto = true;
    }

    /** La persona pide intentar otra vez desde la pantalla final. */
    async reintentarGuardar() {
      if (!this._cerrado || !this._resuelto) return;
      this._resuelto = false;
      this.vista.render(this.vm);
      await this._reintentarPendientes();
      this._resuelto = true;
      this.vista.render(this.vm);
    }

    _cerrarSerie(efecto) {
      const guardado = this._guardarSerie(efecto);
      this._guardados.add(guardado);
      return guardado.finally(() => this._guardados.delete(guardado));
    }

    async _guardarSerie(efecto) {
      const paso = this._paso(efecto.paso);
      // El logro («hoy hiciste mas que la vez pasada») se dice solo al terminar la ULTIMA serie del ejercicio.
      const ultima = efecto.serie >= paso.series && (efecto.lado || 1) >= (paso.lados || 1);
      const conCamara = this._usaCamara(efecto.paso) && this.sesionAbierta;
      const entrada = { efecto, sinCamara: paso.tipo === "camara", token: null, reintentable: !conCamara, enCurso: true };
      this._sinConfirmar.set(claveDe(efecto), entrada);
      let logro = null;
      try {
        if (conCamara) {
          this.sesionAbierta = false;
          const { error, respuesta } = await this.transporte.finalizarSesion();
          if (error || (respuesta && respuesta.guardado === false)) throw error || new Error("sin_guardar");
          logro = (respuesta && respuesta.logro) || null;
        } else {
          // El token se pidio al empezar; si fallo (sin internet, servidor ocupado) `_enviar` pide otro.
          const promesa = this.token;
          entrada.token = await Promise.resolve(promesa).catch((e) => { if (cortaElRecorrido(e)) throw e; return null; });
          logro = await this._enviar(entrada);
        }
        this._sinConfirmar.delete(claveDe(efecto));
      } catch (e) {
        entrada.enCurso = false;
        if (!conCamara) entrada.reintentable = sePuedeReintentar(e);
        if (cortaElRecorrido(e)) this._interrumpir(e.codigo);
        else this._avisar(MSG_GUARDAR, true);
      }
      if (this.vista.alCerrarSerie) this.vista.alCerrarSerie({ logro, ultima });
      return paso;
    }

    async _detener(efecto) {
      // Una serie con camara en curso se guarda tal como va (lo realizado hasta ese punto, igual que HU-04).
      if (efecto.enSerie && this._usaCamara(efecto.paso) && this.sesionAbierta) {
        this.sesionAbierta = false;
        const { error, respuesta } = await this.transporte.finalizarSesion();
        // Detener sin haber hecho ninguna repeticion tampoco guarda nada, y eso no es una falla.
        if (error || (respuesta && respuesta.guardado === false && this.estado.conteo > 0)) {
          this._sinConfirmar.set(claveDe(efecto), { efecto, reintentable: false, enCurso: false });
          if (!this._interrupcion) this._avisar(MSG_GUARDAR, true);
        }
      }
      if (efecto.saltar) return;          // el profesional salto el ejercicio: el recorrido sigue
      this._cerrar();
      await this._asegurarGuardado();
      this._alFinal("alDetener");
    }

    async _terminar() {
      this._cerrar();
      await this._asegurarGuardado();
      this._alFinal("alTerminar");
    }

    _alFinal(metodo) {
      if (this._interrupcion && this.vista.alInterrumpir) this.vista.alInterrumpir(this._interrupcion, this.vm);
      else this.vista[metodo](this.vm);
    }

    _cerrar() {
      this._cerrado = true;
      clearTimeout(this._plazoCorte);
      if (this.vista.alCorte) this.vista.alCorte("");
      if (this._ticker !== null) { this.reloj.parar(this._ticker); this._ticker = null; }
      if (this.transporte) this.transporte.cerrarTodo();
    }
  }

  Ejecutor.mensajeDeCamara = mensajeDeCamara;
  return Ejecutor;
});
