// Pruebas de la maquina de estados del recorrido de la capsula (app/static/js/capsula/maquina.js).
// Es pura: se le da el instante actual en cada llamada, asi que el tiempo se simula sin esperar.
const test = require("node:test");
const assert = require("node:assert/strict");
const M = require("../../app/static/js/capsula/maquina.js");

const camara = (extra = {}) => ({ tipo: "camara", series: 2, lados: 1, cantidad: 5, unidad: "repeticiones", objetivo_camara: 5, descanso_seg: 60, video: null, ...extra });
const tiempo = (extra = {}) => ({ tipo: "tiempo", series: 1, lados: 1, cantidad: 10, unidad: "segundos", descanso_seg: 0, video: null, ...extra });
const declarado = (extra = {}) => ({ tipo: "declarado", series: 1, lados: 1, cantidad: 10, unidad: "pasos", descanso_seg: 0, video: null, ...extra });
const plan = (...pasos) => ({ pasos, extension_descanso_seg: 30, max_extensiones: 3 });

// Avanza con una secuencia de eventos y junta todos los efectos.
function correr(estado, ...eventos) {
  let e = estado; const efectos = [];
  for (const [evento, ahora] of eventos) { const r = M.transicion(e, evento, ahora ?? 0); e = r.estado; efectos.push(...r.efectos); }
  return { e, efectos };
}
const tipos = (efectos) => efectos.map((f) => f.tipo);

test("empieza presentando el primer ejercicio y no cuenta nada hasta que la persona pulsa Empezar", () => {
  const { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }]);
  assert.equal(e.fase, M.FASE.PRESENTANDO);
  assert.equal(e.paso, 0);
  const sin = M.transicion(e, { tipo: "cuadro", conteo: 9 }, 0);               // un cuadro antes de empezar no cuenta
  assert.equal(sin.estado.conteo, 0);
});

test("si el ejercicio tiene video lo muestra primero y se puede saltar", () => {
  const { e } = correr(M.crear(plan(camara({ video: "videos/x.mp4" }))), [{ tipo: "empezar" }]);
  assert.equal(e.fase, M.FASE.VIDEO);
  assert.equal(correr(e, [{ tipo: "saltar_video" }]).e.fase, M.FASE.PRESENTANDO);
  assert.equal(correr(e, [{ tipo: "video_terminado" }]).e.fase, M.FASE.PRESENTANDO);
});

test("sin video el flujo sigue sin error", () => {
  assert.equal(correr(M.crear(plan(camara())), [{ tipo: "empezar" }]).e.fase, M.FASE.PRESENTANDO);
});

test("con camara: al llegar al conteo objetivo cierra la serie y pasa al descanso; el conteo solo sube", () => {
  let { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000]);
  assert.equal(e.fase, M.FASE.EJECUTANDO);
  ({ e } = correr(e, [{ tipo: "cuadro", conteo: 3 }], [{ tipo: "cuadro", conteo: 2 }]));
  assert.equal(e.conteo, 3);                                                     // un valor menor no baja el conteo
  const r = correr(e, [{ tipo: "cuadro", conteo: 5 }, 2000]);
  assert.equal(r.e.fase, M.FASE.DESCANSANDO);
  assert.equal(r.e.descansoFin, 2000 + 60 * 1000);
  const cierre = r.efectos.find((f) => f.tipo === M.EFECTO.CERRAR_SERIE);
  assert.deepEqual([cierre.serie, cierre.resultado.medicion, cierre.resultado.valor, cierre.resultado.objetivo], [1, "camara", 5, 5]);
});

test("el descanso termina por marca de tiempo aunque no hayan llegado ticks: un solo tick tardio basta", () => {
  let { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "cuadro", conteo: 5 }, 1000]);
  assert.equal(e.fase, M.FASE.DESCANSANDO);
  const dormido = M.transicion(e, { tipo: "tick" }, 1000 + 59 * 1000);          // faltaba 1 s
  assert.equal(dormido.estado.fase, M.FASE.DESCANSANDO);
  // La ventana perdio el foco 10 minutos y el navegador freno los temporizadores: al volver llega UN tick.
  const despierta = M.transicion(e, { tipo: "tick" }, 1000 + 10 * 60 * 1000);
  assert.equal(despierta.estado.fase, M.FASE.EJECUTANDO);                        // paso a la serie siguiente
  assert.equal(despierta.estado.serie, 2);
  assert.deepEqual(tipos(despierta.efectos), [M.EFECTO.ABRIR_SERIE]);
});

test("el descanso se puede extender hasta 3 veces y la extension se suma a lo que falta", () => {
  let { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "cuadro", conteo: 5 }, 0]);
  assert.equal(e.descansoFin, 60000);
  ({ e } = correr(e, [{ tipo: "mas_tiempo" }, 50000]));                           // con 10 s restantes
  assert.equal(e.descansoFin, 90000);                                            // quedan 40 s, no 30
  assert.equal(M.vista(e, 50000).segundosDescanso, 40);
  ({ e } = correr(e, [{ tipo: "mas_tiempo" }], [{ tipo: "mas_tiempo" }]));
  assert.equal(e.extensiones, 3);
  assert.equal(M.vista(e, 50000).puedeExtender, false);
  const de_mas = correr(e, [{ tipo: "mas_tiempo" }]);
  assert.equal(de_mas.e.descansoFin, e.descansoFin);                             // la cuarta no hace nada
});

test("tras el ultimo descanso de un ejercicio presenta el siguiente (con su video si lo tiene)", () => {
  const p = plan(camara({ series: 1 }), declarado({ video: "videos/y.mp4" }));
  let { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "cuadro", conteo: 5 }, 0]);
  assert.equal(e.fase, M.FASE.DESCANSANDO);
  ({ e } = correr(e, [{ tipo: "tick" }, 60000]));
  assert.deepEqual([e.fase, e.paso], [M.FASE.VIDEO, 1]);
});

test("paso de tiempo: la cuenta regresiva se calcula por marca de tiempo y completa solo", () => {
  let { e } = correr(M.crear(plan(tiempo())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 5000]);
  assert.equal(e.tiempoFin, 15000);
  assert.equal(M.vista(e, 8000).segundosTiempo, 7);
  assert.equal(correr(e, [{ tipo: "tick" }, 14999]).e.fase, M.FASE.EJECUTANDO);
  const r = correr(e, [{ tipo: "tick" }, 15000]);
  assert.equal(r.e.fase, M.FASE.TERMINADA);
  assert.deepEqual(r.efectos[0].resultado, { medicion: "tiempo", valor: 10, objetivo: 10, completa: true });
});

test("paso en minutos: la duracion es cantidad x 60 s", () => {
  const { e } = correr(M.crear(plan(tiempo({ unidad: "minutos", cantidad: 30 }))), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0]);
  assert.equal(e.tiempoFin, 30 * 60 * 1000);
});

test("paso declarado: termina cuando la persona pulsa Termine y se guarda como declarado", () => {
  let { e } = correr(M.crear(plan(declarado())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0]);
  assert.equal(correr(e, [{ tipo: "tick" }, 999999]).e.fase, M.FASE.EJECUTANDO);   // el tiempo no lo termina
  const r = correr(e, [{ tipo: "termine" }, 1]);
  assert.equal(r.e.fase, M.FASE.TERMINADA);
  assert.equal(r.efectos[0].resultado.medicion, "declarada");
});

test("un paso de tiempo con dos lados vuelve a presentarse para el otro lado, sin descanso", () => {
  const p = plan(tiempo({ lados: 2 }));
  let { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "tick" }, 10000]);
  assert.deepEqual([e.fase, e.lado, e.aviso], [M.FASE.PRESENTANDO, 2, "otro_lado"]);
  ({ e } = correr(e, [{ tipo: "comenzar" }, 20000]));
  assert.equal(e.tiempoFin, 30000);
  const fin = correr(e, [{ tipo: "tick" }, 30000]);
  assert.equal(fin.e.fase, M.FASE.TERMINADA);
  assert.equal(fin.e.completadas.length, 2);
});

test("con camara los dos lados cuentan juntos: el objetivo ya trae el total", () => {
  const p = plan(camara({ lados: 2, cantidad: 5, objetivo_camara: 10, series: 1 }));
  let { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0]);
  assert.equal(M.vista(e, 0).objetivo, 10);
  assert.equal(correr(e, [{ tipo: "cuadro", conteo: 9 }]).e.fase, M.FASE.EJECUTANDO);
  assert.equal(correr(e, [{ tipo: "cuadro", conteo: 10 }]).e.fase, M.FASE.TERMINADA);
});

test("recorre toda la capsula en orden y termina", () => {
  const p = plan(declarado(), tiempo(), camara({ series: 1 }));
  const { e, efectos } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "termine" }, 1],
    [{ tipo: "comenzar" }, 2], [{ tipo: "tick" }, 12000], [{ tipo: "comenzar" }, 13000], [{ tipo: "cuadro", conteo: 5 }, 14000]);
  assert.equal(e.fase, M.FASE.TERMINADA);                                        // el ultimo tiene descanso de 60 s pero ya no hay mas: no lo espera
  assert.equal(tipos(efectos).filter((t) => t === M.EFECTO.CERRAR_SERIE).length, 3);
  assert.equal(tipos(efectos).filter((t) => t === M.EFECTO.TERMINAR).length, 1);
});

test("el ultimo ejercicio termina la capsula sin descanso", () => {
  const { e, efectos } = correr(M.crear(plan(declarado())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "termine" }, 1]);
  assert.equal(e.fase, M.FASE.TERMINADA);
  assert.ok(tipos(efectos).includes(M.EFECTO.TERMINAR));
});

test("detener en cualquier momento corta el recorrido y avisa si habia una serie en curso para guardarla", () => {
  const base = M.crear(plan(camara(), declarado()));
  for (const eventos of [[[{ tipo: "empezar" }]], [[{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0]],
                         [[{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "cuadro", conteo: 5 }, 1]]]) {
    const { e } = correr(base, ...eventos);
    const r = M.transicion(e, { tipo: "detener" }, 5);
    assert.equal(r.estado.fase, M.FASE.DETENIDA);
    assert.equal(r.efectos[0].tipo, M.EFECTO.DETENER);
    assert.equal(r.efectos[0].enSerie, e.fase === M.FASE.EJECUTANDO);
  }
});

test("una vez detenida o terminada ya no cambia", () => {
  const { e } = correr(M.crear(plan(declarado())), [{ tipo: "empezar" }], [{ tipo: "detener" }]);
  for (const ev of ["empezar", "comenzar", "termine", "tick", "mas_tiempo", "detener"]) {
    const r = M.transicion(e, { tipo: ev }, 1e9);
    assert.equal(r.estado.fase, M.FASE.DETENIDA);
    assert.deepEqual(r.efectos, []);
  }
});

test("la vista indica «Ejercicio N de M», la serie y cuantos ejercicios ya se completaron", () => {
  const p = plan(declarado(), declarado(), declarado());
  const { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "termine" }, 1], [{ tipo: "comenzar" }, 2]);
  const v = M.vista(e, 3);
  assert.deepEqual([v.numero, v.total, v.ejerciciosCompletos, v.fase], [2, 3, 1, M.FASE.EJECUTANDO]);
});

test("una capsula sin pasos no arranca", () => {
  const r = M.transicion(M.crear(plan()), { tipo: "empezar" }, 0);
  assert.equal(r.estado.fase, M.FASE.INICIAL);
});

test("la maquina no muta el estado que recibe", () => {
  const e0 = M.crear(plan(camara()));
  const copia = JSON.stringify(e0);
  M.transicion(e0, { tipo: "empezar" }, 0);
  assert.equal(JSON.stringify(e0), copia);
});

test("empieza por el primer ejercicio que falta hoy (paso inicial del plan)", () => {
  const p = { ...plan(declarado(), declarado(), declarado()), paso_inicial: 2 };
  const { e } = correr(M.crear(p), [{ tipo: "empezar" }]);
  assert.equal(e.paso, 2);
  assert.equal(M.vista(e, 0).numero, 3);
});

test("si la camara no sirve el ejercicio sigue como declarado, con el total de ambos lados, y se guarda como tal", () => {
  const p = plan(camara({ series: 1, lados: 2, cantidad: 5, objetivo_camara: 10 }));
  let { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "camara_no_disponible" }, 1]);
  assert.equal(e.fase, M.FASE.EJECUTANDO);
  assert.equal(e.aviso, "sin_camara");
  assert.equal(M.vista(e, 1).sinCamara, true);
  const pausa = M.transicion(e, { tipo: "pausar" }, 2);                         // sin camara es declarado: no se pausa
  assert.deepEqual(pausa.efectos, []);
  assert.equal(pausa.estado.pausadoDesde, null);
  assert.equal(correr(e, [{ tipo: "cuadro", conteo: 99 }, 2]).e.fase, M.FASE.EJECUTANDO);   // ya no cuenta con camara
  const r = correr(e, [{ tipo: "termine" }, 3]);
  assert.equal(r.e.fase, M.FASE.TERMINADA);
  assert.deepEqual(r.efectos[0].resultado, { medicion: "declarada", valor: 10, objetivo: 10, completa: true });
});

test("saltar un ejercicio solo existe en la sesion supervisada y no guarda nada del saltado", () => {
  const normal = plan(declarado(), declarado());
  const a = correr(M.crear(normal), [{ tipo: "empezar" }], [{ tipo: "saltar_paso" }, 0]);
  assert.equal(a.e.paso, 0);                                                     // la persona mayor no puede saltar
  const supervisado = { ...plan(declarado(), camara()), permite_saltar: true };
  let { e, efectos } = correr(M.crear(supervisado), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "saltar_paso" }, 1]);
  assert.deepEqual([e.fase, e.paso], [M.FASE.PRESENTANDO, 1]);
  assert.equal(efectos.filter((f) => f.tipo === M.EFECTO.CERRAR_SERIE).length, 0);
  assert.equal(efectos.find((f) => f.tipo === M.EFECTO.DETENER).saltar, true);
  const ultimo = correr(e, [{ tipo: "saltar_paso" }, 2]);
  assert.equal(ultimo.e.fase, M.FASE.TERMINADA);
});

test("pausar congela la cuenta regresiva y reanudar la retoma con lo que faltaba", () => {
  const { e, efectos } = correr(M.crear(plan(tiempo({ cantidad: 10 }))),
    [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000], [{ tipo: "pausar" }, 4000]);
  assert.equal(e.pausadoDesde, 4000);
  assert.deepEqual(tipos(efectos).slice(-1), [M.EFECTO.PAUSAR]);
  assert.equal(M.transicion(e, { tipo: "tick" }, 20000).estado.fase, M.FASE.EJECUTANDO);   // ni con el reloj adelantado termina (pestaña en segundo plano)
  assert.equal(M.vista(e, 20000).segundosTiempo, 7);                                       // 7 s quedaban al pausar
  assert.equal(M.vista(e, 20000).pausado, true);
  const r = M.transicion(e, { tipo: "reanudar" }, 20000);
  assert.equal(r.estado.tiempoFin, 27000);                                                 // 11000 + 16000 de pausa
  assert.equal(r.estado.pausadoDesde, null);
  assert.deepEqual(tipos(r.efectos), [M.EFECTO.REANUDAR]);
  assert.equal(M.transicion(r.estado, { tipo: "tick" }, 26999).estado.fase, M.FASE.EJECUTANDO);
  assert.equal(M.transicion(r.estado, { tipo: "tick" }, 27000).estado.fase, M.FASE.TERMINADA);
});

test("en pausa los cuadros de la cámara no cuentan; al reanudar el conteo sigue donde iba", () => {
  let { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000],
    [{ tipo: "cuadro", conteo: 2 }, 1100], [{ tipo: "pausar" }, 1200]);
  ({ e } = correr(e, [{ tipo: "cuadro", conteo: 5 }, 1300]));          // objetivo 5: sin pausa cerraría la serie
  assert.equal(e.conteo, 2);
  assert.equal(e.fase, M.FASE.EJECUTANDO);
  ({ e } = correr(e, [{ tipo: "reanudar" }, 1400], [{ tipo: "cuadro", conteo: 5 }, 1500]));
  assert.equal(e.fase, M.FASE.DESCANSANDO);
});

test("pausar con el tiempo ya cumplido: al reanudar termina en el primer tick", () => {
  const { e } = correr(M.crear(plan(tiempo({ cantidad: 10 }))),
    [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000], [{ tipo: "pausar" }, 12000]);   // fin 11000: ya se cumplió
  const r = M.transicion(e, { tipo: "reanudar" }, 20000);
  assert.equal(r.estado.tiempoFin, 19000);                                                // 11000 + 8000 de pausa
  assert.equal(M.transicion(r.estado, { tipo: "tick" }, 20000).estado.fase, M.FASE.TERMINADA);
});

test("pausar o reanudar repetido no hace nada la segunda vez", () => {
  const base = correr(M.crear(plan(tiempo())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000]);
  const dosPausas = correr(base.e, [{ tipo: "pausar" }, 2000], [{ tipo: "pausar" }, 3000]);
  assert.deepEqual(tipos(dosPausas.efectos), [M.EFECTO.PAUSAR]);
  assert.equal(dosPausas.e.pausadoDesde, 2000);
  const dosReanudar = correr(dosPausas.e, [{ tipo: "reanudar" }, 4000], [{ tipo: "reanudar" }, 5000]);
  assert.deepEqual(tipos(dosReanudar.efectos), [M.EFECTO.REANUDAR]);
  assert.equal(dosReanudar.e.tiempoFin, 13000);                                           // 11000 + 2000 de pausa, una sola vez
  const sinPausa = M.transicion(base.e, { tipo: "reanudar" }, 2000);
  assert.deepEqual(sinPausa.efectos, []);
  assert.deepEqual(sinPausa.estado, base.e);
});

test("un ejercicio declarado no se pausa y fuera de ejecutando tampoco", () => {
  const presentando = correr(M.crear(plan(declarado())), [{ tipo: "empezar" }]);
  const enPresentando = M.transicion(presentando.e, { tipo: "pausar" }, 500);
  assert.equal(enPresentando.estado.pausadoDesde, null);
  assert.deepEqual(enPresentando.efectos, []);
  const ejecutando = correr(presentando.e, [{ tipo: "comenzar" }, 1000]);
  assert.equal(ejecutando.e.fase, M.FASE.EJECUTANDO);
  const enEjecutando = M.transicion(ejecutando.e, { tipo: "pausar" }, 2000);
  assert.equal(enEjecutando.estado.pausadoDesde, null);
  assert.deepEqual(enEjecutando.efectos, []);
});

test("detener en pausa corta el recorrido y limpia la pausa", () => {
  const { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000], [{ tipo: "pausar" }, 2000]);
  const r = M.transicion(e, { tipo: "detener" }, 3000);
  assert.equal(r.estado.fase, M.FASE.DETENIDA);
  assert.equal(r.estado.pausadoDesde, null);
  assert.deepEqual(tipos(r.efectos), [M.EFECTO.DETENER]);
  assert.equal(r.efectos[0].enSerie, true);
});

test("saltar el ejercicio en pausa deja el siguiente sin pausa", () => {
  const supervisado = { ...plan(camara(), camara()), permite_saltar: true };
  const { e } = correr(M.crear(supervisado), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000], [{ tipo: "pausar" }, 2000]);
  const r = M.transicion(e, { tipo: "saltar_paso" }, 3000);
  assert.equal(r.estado.fase, M.FASE.PRESENTANDO);
  assert.equal(r.estado.paso, 1);
  assert.equal(r.estado.pausadoDesde, null);
});

test("si la cámara deja de servir en pausa, se quita la pausa y el paso sigue como declarado", () => {
  const { e } = correr(M.crear(plan(camara())), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 1000], [{ tipo: "pausar" }, 2000]);
  const r = M.transicion(e, { tipo: "camara_no_disponible" }, 3000);
  assert.equal(r.estado.pausadoDesde, null);
  assert.equal(r.estado.sinCamara[0], true);
});

// ---- (capa 8, 13-3) los ejercicios de tiempo no corren solos
test("tras el descanso, una serie de tiempo espera un toque: no empieza a correr sin nadie", () => {
  const p = plan(tiempo({ series: 2, descanso_seg: 20 }));
  let { e } = correr(M.crear(p), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "tick" }, 10000]);
  assert.equal(e.fase, M.FASE.DESCANSANDO);
  ({ e } = correr(e, [{ tipo: "tick" }, 30000], [{ tipo: "tick" }, 3600000]));
  assert.deepEqual([e.fase, e.serie, e.completadas.length], [M.FASE.PRESENTANDO, 2, 1]);
  ({ e } = correr(e, [{ tipo: "comenzar" }, 3600000]));
  assert.equal(e.tiempoFin, 3610000);
});

test("con dos series de tiempo sin descanso la segunda tambien espera un toque", () => {
  const { e } = correr(M.crear(plan(tiempo({ series: 2 }))), [{ tipo: "empezar" }], [{ tipo: "comenzar" }, 0], [{ tipo: "tick" }, 10000]);
  assert.deepEqual([e.fase, e.serie], [M.FASE.PRESENTANDO, 2]);
});
