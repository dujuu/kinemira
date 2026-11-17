// Pruebas de la guía de encuadre (app/static/js/guia/encuadre.js): con cuerpos sintéticos, sin cámara ni navegador.
const test = require("node:test");
const assert = require("node:assert/strict");
const { Encuadre, evaluar, UMBRALES } = require("../../app/static/js/guia/encuadre.js");

/** 33 puntos BlazePose repartidos en un rectángulo: centro `cx`, altura `alto` desde `arriba`, ancho `ancho`; el tronco (11, 12, 23, 24) en el centro. */
function cuerpo({ cx = 0.5, alto = 0.7, arriba = 0.1, ancho = 0.3, visibilidad = 0.95 } = {}) {
  const puntos = Array.from({ length: 33 }, (_, i) => [cx - ancho / 2 + (ancho * (i % 5)) / 4, arriba + (alto * i) / 32, visibilidad]);
  puntos[11] = [cx - 0.05, arriba + alto * 0.25, visibilidad]; puntos[12] = [cx + 0.05, arriba + alto * 0.25, visibilidad];
  puntos[23] = [cx - 0.04, arriba + alto * 0.55, visibilidad]; puntos[24] = [cx + 0.04, arriba + alto * 0.55, visibilidad];
  return puntos;
}

// ------------------------------------------------------------------------------------------------ evaluar
test("una persona centrada y de buen tamaño está bien encuadrada", () => {
  assert.equal(evaluar(cuerpo()), "completo");
});

test("izquierda y derecha son las de la PERSONA, no las de la imagen cruda (el video enviado no va espejado)", () => {
  // En la imagen cruda su lado derecho queda hacia la izquierda: un cuerpo corrido hacia la izquierda de la imagen está a SU derecha
  // del centro, y debe moverse hacia SU izquierda.
  assert.equal(evaluar(cuerpo({ cx: 0.2 })), "izquierda");
  assert.equal(evaluar(cuerpo({ cx: 0.8 })), "derecha");
});

test("un cuerpo que se sale por un borde pide moverse hacia el otro lado, aunque el centro parezca bien", () => {
  assert.equal(evaluar(cuerpo({ cx: 0.5, ancho: 0.99 })), "atras");                    // toca los dos bordes
  assert.equal(evaluar(cuerpo({ cx: 0.2, ancho: 0.4 })), "izquierda");                  // toca el borde izquierdo de la imagen
  assert.equal(evaluar(cuerpo({ cx: 0.82, ancho: 0.4 })), "derecha");
});

test("demasiado cerca pide un paso atrás y demasiado lejos pide acercarse", () => {
  assert.equal(evaluar(cuerpo({ alto: 0.98, arriba: 0.01 })), "atras");
  assert.equal(evaluar(cuerpo({ alto: 0.2, arriba: 0.4 })), "adelante");
});

test("sentada, ocupando menos alto, sigue estando bien si no es demasiado poco", () => {
  assert.equal(evaluar(cuerpo({ alto: 0.5, arriba: 0.3 })), "completo");
});

test("con pocos puntos visibles o sin puntos no se juzga nada", () => {
  assert.equal(evaluar(cuerpo({ visibilidad: 0.2 })), null);
  assert.equal(evaluar(undefined), null);
  assert.equal(evaluar(null), null);
  assert.equal(evaluar([]), null);
  assert.equal(evaluar(cuerpo().slice(0, UMBRALES.MIN_PUNTOS - 1).map((p) => [p[0], p[1], 0.95])), null);
});

test("un punto poco visible no cuenta aunque esté en el borde", () => {
  const c = cuerpo();
  c[27] = [0.0, 0.9, 0.1];                                                              // un tobillo «fantasma» en el borde, con visibilidad baja
  assert.equal(evaluar(c), "completo");
});

// ------------------------------------------------------------------------------------------------ Encuadre (cuándo decirlo)
function crear() {
  const reloj = { t: 0 };
  return { guia: new Encuadre({ ahora: () => reloj.t }), reloj };
}
const cuadro = (extra) => ({ detectado: true, landmarks: cuerpo(extra) });

test("un problema se dice al aparecer y no se repite antes de siete segundos", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), "izquierda");
  reloj.t = 3000;
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), null);
  reloj.t = 6999;
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), null);
  reloj.t = 7000;
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), "izquierda");
});

test("si el problema cambia, se dice el nuevo de inmediato", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), "izquierda");
  reloj.t = 500;
  assert.equal(guia.decir(cuadro({ alto: 0.98, arriba: 0.01 })), "atras");
});

test("«completo» se confirma una sola vez, la primera que queda bien, y no en cada cuadro", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir(cuadro()), "completo");
  for (let t = 50; t < 20000; t += 50) { reloj.t = t; assert.equal(guia.decir(cuadro()), null); }
});

test("si se sale y vuelve a quedar bien, se confirma otra vez", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir(cuadro()), "completo");
  reloj.t = 1000;
  assert.equal(guia.decir(cuadro({ cx: 0.85 })), "derecha");
  reloj.t = 2000;
  assert.equal(guia.decir(cuadro()), "completo");
});

test("sin persona se pide ponerse frente a la cámara, con el mismo ritmo", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir({ detectado: false }), "sin_persona");
  reloj.t = 2000;
  assert.equal(guia.decir({ detectado: false }), null);
  reloj.t = 7500;
  assert.equal(guia.decir({ detectado: false }), "sin_persona");
});

test("un cuadro sin landmarks (no se puede juzgar) no dice nada ni rompe el ritmo", () => {
  const { guia, reloj } = crear();
  assert.equal(guia.decir({ detectado: true }), null);
  assert.equal(guia.decir(null), null);
  reloj.t = 100;
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), "izquierda");
});

test("reiniciar (serie nueva) vuelve a confirmar y a avisar desde cero", () => {
  const { guia, reloj } = crear();
  guia.decir(cuadro({ cx: 0.2 }));
  guia.decir(cuadro());
  guia.reiniciar();
  reloj.t = 10;
  assert.equal(guia.decir(cuadro({ cx: 0.2 })), "izquierda");
  reloj.t = 20;
  assert.equal(guia.decir(cuadro()), "completo");
});
