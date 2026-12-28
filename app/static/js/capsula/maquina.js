/*
 * Maquina de estados del RECORRIDO de una capsula (HU-15).
 *
 * Es distinta e independiente de la del motor de vision (app/functions.py): aquella gobierna la deteccion DENTRO de
 * un ejercicio (sin persona, validando postura, contando, persona perdida); esta gobierna el recorrido de la capsula
 * (presentando, ejecutando, descansando, terminada). No se mezclan: lo unico que cruza de una a otra es el conteo de
 * repeticiones, que llega del backend en cada cuadro procesado.
 *
 * Es PURA: no toca el DOM, ni la camara, ni el reloj. Recibe el instante actual (`ahora`, en milisegundos) en cada
 * llamada. Eso hace dos cosas: se prueba con `node --test` sin navegador, y el descanso y la cuenta regresiva se
 * calculan por MARCA DE TIEMPO (cuando termina) y no sumando intervalos, asi siguen correctos aunque la ventana
 * pierda el foco y el navegador frene los temporizadores.
 *
 * Forma del plan (lo arma app/services/recorrido.py): { pasos: [ { tipo: 'camara'|'tiempo'|'declarado',
 *   series, lados, cantidad, unidad, objetivo_camara, descanso_seg, video, ... } ], extension_descanso_seg, max_extensiones }
 *
 * Uso:  let r = Maquina.crear(plan);  r = Maquina.transicion(r.estado, { tipo: 'empezar' }, ahora);
 *       r.estado = nuevo estado;  r.efectos = lo que el ejecutor debe hacer (ver EFECTO).
 */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) {
    module.exports = fabrica();
  } else {
    raiz.Kinemira = raiz.Kinemira || {};
    raiz.Kinemira.Maquina = fabrica();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const FASE = {
    INICIAL: "inicial",
    VIDEO: "video",
    PRESENTANDO: "presentando",
    EJECUTANDO: "ejecutando",
    DESCANSANDO: "descansando",
    TERMINADA: "terminada",
    DETENIDA: "detenida",
  };

  // Lo que el ejecutor debe HACER como consecuencia de una transicion (la maquina solo lo pide).
  const EFECTO = {
    ABRIR_SERIE: "abrir_serie",        // empezar a medir una serie: { paso, serie, lado }
    CERRAR_SERIE: "cerrar_serie",      // la serie llego a su fin: { paso, serie, lado, resultado }  (resultado: ver abajo)
    DETENER: "detener",                // el recorrido se corto: { paso, serie, lado, haciaSerie }
    TERMINAR: "terminar",              // se completo toda la capsula
    PAUSAR: "pausar",                  // el ejercicio en ejecucion se pauso (la camara deja de enviar cuadros)
    REANUDAR: "reanudar",              // el ejercicio pausado sigue (la camara vuelve a enviar cuadros)
  };

  const MS = 1000;

  function crear(plan, opciones = {}) {
    return {
      plan,
      fase: FASE.INICIAL,
      paso: opciones.pasoInicial ?? plan.paso_inicial ?? 0,   // indice del paso actual (el primero que falta hoy)
      sinCamara: {},          // pasos de camara que se hacen declarados porque la camara no esta disponible
      serie: 1,               // serie actual (desde 1)
      lado: 1,                // lado actual (desde 1; solo pasos de tiempo y declarados con dos lados)
      conteo: 0,              // repeticiones contadas por la camara en la serie en curso
      tiempoFin: null,        // marca de tiempo en que termina la cuenta regresiva de un paso de tiempo
      pausadoDesde: null,     // marca de tiempo en que se pauso el ejercicio en ejecucion (null = no esta en pausa)
      descansoFin: null,      // marca de tiempo en que termina el descanso
      extensiones: 0,         // veces que se pidio «mas tiempo» en este descanso
      aviso: null,            // texto corto para la pantalla («otro_lado», ...)
      siguiente: null,        // a donde se va cuando termine el descanso: { paso, serie, lado, fase }
      completadas: [],        // series terminadas: { paso, serie, lado, medicion, valor }
    };
  }

  // Un paso de camara cuya camara no se pudo usar se hace como declarado (con el objetivo total de ambos lados).
  function efectivo(e, i) {
    const p = e.plan.pasos[i];
    if (p && p.tipo === "camara" && e.sinCamara[i]) {
      return { ...p, tipo: "declarado", lados: 1, cantidad: p.objetivo_camara };
    }
    return p;
  }
  const pasoActual = (e) => efectivo(e, e.paso);
  const lados = (paso) => (paso.tipo === "camara" ? 1 : paso.lados || 1);   // con camara el motor cuenta ambos lados juntos
  const duracionMs = (paso) => (paso.unidad === "minutos" ? paso.cantidad * 60 : paso.cantidad) * MS;

  function copiar(e, cambios) {
    return { ...e, ...cambios };
  }

  /** Entra a ejecutar la serie/lado indicados: arranca la cuenta regresiva si el paso es de tiempo. */
  function ejecutar(e, paso, serie, lado, ahora, efectos, extra = {}) {
    const p = efectivo(e, paso);
    const nuevo = copiar(e, {
      fase: FASE.EJECUTANDO, paso, serie, lado, conteo: 0, descansoFin: null, extensiones: 0, aviso: null, siguiente: null,
      tiempoFin: p.tipo === "tiempo" ? ahora + duracionMs(p) : null, pausadoDesde: null, ...extra,
    });
    efectos.push({ tipo: EFECTO.ABRIR_SERIE, paso, serie, lado });
    return nuevo;
  }

  /** Presenta un paso (video primero si lo tiene). */
  function presentar(e, paso, serie, lado, aviso = null) {
    const p = efectivo(e, paso);
    const conVideo = Boolean(p.video) && serie === 1 && lado === 1;
    return copiar(e, {
      fase: conVideo ? FASE.VIDEO : FASE.PRESENTANDO, paso, serie, lado, conteo: 0, tiempoFin: null, pausadoDesde: null,
      descansoFin: null, extensiones: 0, aviso, siguiente: null,
    });
  }

  /** Que viene despues de terminar la serie/lado actual. Un paso de tiempo se cuenta solo, asi que cada serie espera un toque: si
   * arrancara sola tras el descanso, quedaria hecha aunque no hubiera nadie. */
  function siguienteDespuesDe(e) {
    const p = pasoActual(e);
    if (e.lado < lados(p)) return { paso: e.paso, serie: e.serie, lado: e.lado + 1, fase: FASE.PRESENTANDO, aviso: "otro_lado", descanso: 0 };
    if (e.serie < p.series) return { paso: e.paso, serie: e.serie + 1, lado: 1, fase: p.tipo === "tiempo" ? FASE.PRESENTANDO : FASE.EJECUTANDO, descanso: p.descanso_seg || 0 };
    if (e.paso + 1 < e.plan.pasos.length) return { paso: e.paso + 1, serie: 1, lado: 1, fase: FASE.PRESENTANDO, descanso: p.descanso_seg || 0 };
    return null;
  }

  /** El kinesiologo (sesion supervisada) salta el ejercicio en curso: no se guarda nada de el. */
  function saltarPaso(e, ahora, efectos) {
    if (e.paso + 1 >= e.plan.pasos.length) {
      efectos.push({ tipo: EFECTO.TERMINAR });
      return copiar(e, { fase: FASE.TERMINADA, tiempoFin: null, pausadoDesde: null, descansoFin: null, aviso: null });
    }
    return presentar(e, e.paso + 1, 1, 1);
  }

  /** La serie/lado en curso se completo: se registra y se pasa a lo que sigue (descanso, otro lado, otro paso o fin). */
  function completarTramo(e, medicion, valor, ahora, efectos) {
    const p = pasoActual(e);
    const resultado = { medicion, valor, objetivo: p.tipo === "camara" ? p.objetivo_camara : p.cantidad, completa: true };
    efectos.push({ tipo: EFECTO.CERRAR_SERIE, paso: e.paso, serie: e.serie, lado: e.lado, resultado });
    const hechas = e.completadas.concat([{ paso: e.paso, serie: e.serie, lado: e.lado, medicion, valor }]);
    const sig = siguienteDespuesDe(e);
    if (sig === null) {
      efectos.push({ tipo: EFECTO.TERMINAR });
      return copiar(e, { fase: FASE.TERMINADA, completadas: hechas, tiempoFin: null, descansoFin: null, aviso: null });
    }
    if (sig.descanso > 0) {
      return copiar(e, { fase: FASE.DESCANSANDO, completadas: hechas, tiempoFin: null, conteo: 0, extensiones: 0,
        descansoFin: ahora + sig.descanso * MS, siguiente: sig, aviso: null });
    }
    return avanzarA(copiar(e, { completadas: hechas }), sig, ahora, efectos);
  }

  function avanzarA(e, sig, ahora, efectos) {
    if (sig.fase === FASE.EJECUTANDO) return ejecutar(e, sig.paso, sig.serie, sig.lado, ahora, efectos);
    return presentar(e, sig.paso, sig.serie, sig.lado, sig.aviso || null);
  }

  /**
   * Una transicion: (estado, evento, ahora) -> { estado, efectos }.
   * Eventos: empezar | saltar_video | comenzar | cuadro{conteo} | reiniciar_conteo | termine | mas_tiempo | tick | detener | pausar | reanudar
   * (pausar/reanudar solo actuan en `ejecutando` de pasos de camara o tiempo; en pausa solo se atiende reanudar, detener,
   * saltar_paso y camara_no_disponible)
   */
  function transicion(estado, evento, ahora) {
    const efectos = [];
    const e = estado;
    const fase = e.fase;

    if (evento.tipo === "detener") {
      if (fase === FASE.TERMINADA || fase === FASE.DETENIDA) return { estado: e, efectos };
      efectos.push({ tipo: EFECTO.DETENER, paso: e.paso, serie: e.serie, lado: e.lado, enSerie: fase === FASE.EJECUTANDO });
      return { estado: copiar(e, { fase: FASE.DETENIDA, tiempoFin: null, pausadoDesde: null, descansoFin: null }), efectos };
    }

    if (evento.tipo === "camara_no_disponible" && fase === FASE.EJECUTANDO && pasoActual(e).tipo === "camara") {
      // La camara no sirvio: este ejercicio sigue como declarado (la persona pulsa «Termine»).
      const sinCamara = { ...e.sinCamara, [e.paso]: true };
      return { estado: copiar(e, { sinCamara, conteo: 0, pausadoDesde: null, aviso: "sin_camara" }), efectos };
    }
    if (evento.tipo === "saltar_paso" && e.plan.permite_saltar && fase !== FASE.INICIAL) {
      if (fase === FASE.EJECUTANDO) efectos.push({ tipo: EFECTO.DETENER, paso: e.paso, serie: e.serie, lado: e.lado, enSerie: true, saltar: true });
      return { estado: saltarPaso(e, ahora, efectos), efectos };
    }

    switch (fase) {
      case FASE.INICIAL:
        if (evento.tipo === "empezar" && e.plan.pasos.length) {
          const inicio = e.paso < e.plan.pasos.length ? e.paso : 0;
          return { estado: presentar(e, inicio, 1, 1), efectos };
        }
        break;

      case FASE.VIDEO:
        if (evento.tipo === "saltar_video" || evento.tipo === "video_terminado") {
          return { estado: copiar(e, { fase: FASE.PRESENTANDO }), efectos };
        }
        break;

      case FASE.PRESENTANDO:
        if (evento.tipo === "comenzar") return { estado: ejecutar(e, e.paso, e.serie, e.lado, ahora, efectos), efectos };
        break;

      case FASE.EJECUTANDO: {
        const p = pasoActual(e);
        // La conexion con el servidor se corto y volvio: el motor abre una sesion nueva y cuenta desde cero, asi que la pantalla tambien
        // (si no, mostraria las repeticiones de antes del corte y la persona haria de mas o de menos sin saberlo).
        if (p.tipo === "camara" && evento.tipo === "reiniciar_conteo") return { estado: copiar(e, { conteo: 0 }), efectos };
        if (e.pausadoDesde !== null) {
          // En pausa solo se reanuda; cuadros, ticks y «Termine» se ignoran. La cuenta regresiva se corre lo que duro la
          // pausa (por marca de tiempo, no sumando intervalos), asi retoma con lo que faltaba.
          if (evento.tipo !== "reanudar") break;
          const tiempoFin = e.tiempoFin === null ? null : e.tiempoFin + (ahora - e.pausadoDesde);
          efectos.push({ tipo: EFECTO.REANUDAR });
          return { estado: copiar(e, { tiempoFin, pausadoDesde: null }), efectos };
        }
        if (evento.tipo === "pausar" && p.tipo !== "declarado") {
          efectos.push({ tipo: EFECTO.PAUSAR });
          return { estado: copiar(e, { pausadoDesde: ahora }), efectos };
        }
        if (p.tipo === "camara" && evento.tipo === "cuadro") {
          const conteo = Math.max(e.conteo, Number(evento.conteo) || 0);      // el conteo del motor solo sube
          if (conteo >= p.objetivo_camara) {
            return { estado: completarTramo(copiar(e, { conteo }), "camara", conteo, ahora, efectos), efectos };
          }
          return { estado: copiar(e, { conteo }), efectos };
        }
        if (p.tipo === "tiempo" && evento.tipo === "tick" && e.tiempoFin !== null && ahora >= e.tiempoFin) {
          return { estado: completarTramo(e, "tiempo", p.unidad === "minutos" ? p.cantidad * 60 : p.cantidad, ahora, efectos), efectos };
        }
        if (p.tipo === "declarado" && evento.tipo === "termine") {
          return { estado: completarTramo(e, "declarada", p.cantidad, ahora, efectos), efectos };
        }
        break;
      }

      case FASE.DESCANSANDO:
        if (evento.tipo === "tick" && e.descansoFin !== null && ahora >= e.descansoFin) {
          return { estado: avanzarA(e, e.siguiente, ahora, efectos), efectos };
        }
        if (evento.tipo === "mas_tiempo" && e.extensiones < (e.plan.max_extensiones ?? 3)) {
          const extra = (e.plan.extension_descanso_seg ?? 30) * MS;
          // Se suma a lo que falta (no al instante actual): pedirlo con 10 s restantes deja 40 s, no 30.
          return { estado: copiar(e, { descansoFin: e.descansoFin + extra, extensiones: e.extensiones + 1 }), efectos };
        }
        break;

      default:
        break;
    }
    return { estado: e, efectos };
  }

  /** Datos ya calculados para dibujar la pantalla (sin logica en la vista). */
  function vista(estado, ahora) {
    const pasos = estado.plan.pasos;
    const p = pasos.length ? efectivo(estado, estado.paso) : null;
    const restante = (fin, desde = ahora) => (fin === null ? null : Math.max(0, Math.ceil((fin - desde) / MS)));
    const total = pasos.length;
    const hechosCompletos = new Set();
    const porPaso = {};
    estado.completadas.forEach((c) => { porPaso[c.paso] = (porPaso[c.paso] || 0) + 1; });
    pasos.forEach((_, i) => { const q = efectivo(estado, i); if ((porPaso[i] || 0) >= q.series * lados(q)) hechosCompletos.add(i); });
    return {
      fase: estado.fase,
      numero: Math.min(estado.paso + 1, total),         // «Ejercicio 2 de 6»
      total,
      paso: p,
      serie: estado.serie,
      series: p ? p.series : 0,
      lado: estado.lado,
      lados: p ? lados(p) : 1,
      conteo: estado.conteo,
      objetivo: p && p.tipo === "camara" ? p.objetivo_camara : null,
      segundosTiempo: restante(estado.tiempoFin, estado.pausadoDesde ?? ahora),   // en pausa la cuenta queda congelada
      pausado: estado.pausadoDesde !== null,
      segundosDescanso: restante(estado.descansoFin),
      puedeExtender: estado.fase === FASE.DESCANSANDO && estado.extensiones < (estado.plan.max_extensiones ?? 3),
      aviso: estado.aviso,
      sinCamara: Boolean(estado.sinCamara[estado.paso]),
      ejerciciosCompletos: hechosCompletos.size,
      siguiente: estado.siguiente ? pasos[estado.siguiente.paso] : null,
    };
  }

  return { FASE, EFECTO, crear, transicion, vista };
});
