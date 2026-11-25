/*
  Motor de las figuras de demostración de los ejercicios: un esqueleto de palitos que se arma desde ángulos de articulaciones.

  Es puro (sin Vue ni DOM) para poder probarlo con node. Los datos de cada ejercicio están en figuras.json: una lista de poses
  («inicio», «llegada»…) que la figura recorre en bucle. Dos vistas, como el motor de visión:
    - «perfil»: la persona mira hacia la derecha; [0] es la pierna/brazo cercano a la cámara y [1] el lejano.
    - «frente»: la persona mira al espectador; [0] es el lado derecho de la pantalla y [1] el izquierdo.

  Ángulos en grados. Perfil: cadera y hombro 0 = colgando, + = hacia adelante; rodilla y codo = flexión; pie = inclinación respecto
  de la pierna (+ = puntas hacia abajo); tronco + = inclinado hacia adelante. Frente: cadera/hombro = separación lateral hacia afuera.
  Todas las poses de un ejercicio deben tener la misma forma de datos; lo que falte toma el valor de reposo (POR_DEFECTO).
*/
export const ANCHO = 200;
export const ALTO = 260;
export const SUELO = 240;
export const CX = 100;

export const LARGO = { muslo: 52, pierna: 50, tronco: 70, cuello: 12, cabeza: 13, brazo: 34, antebrazo: 30, pie: 20, talon: 6, suela: 8, hombros: 26, caderas: 12 };

const POR_DEFECTO = {
  perfil: { tronco: 0, cabeza: 0, cabezaDx: 0, dx: 0, fija: 0, elev: 0, cadera: [0, 0], rodilla: [0, 0], pie: [0, 0], hombro: [6, -6], codo: [10, 10] },
  frente: { cadera: [0, 0], flex: [0, 0], rodilla: [0, 0], hombro: [8, 8], codo: [0, 0], giro: 0, ancho: 1, dx: 0 },
};

const rad = (g) => (g * Math.PI) / 180;
const lerp = (a, b, t) => a + (b - a) * t;
const suave = (t) => t * t * (3 - 2 * t);

function mezclar(a, b, t) {
  if (Array.isArray(a)) return a.map((v, i) => lerp(v, b[i], t));
  return lerp(a, b, t);
}

/** Completa una pose con los valores de reposo de su vista. */
export function poseCompleta(vista, pose) {
  const base = POR_DEFECTO[vista];
  const salida = {};
  for (const k of Object.keys(base)) {
    const v = pose && pose[k] !== undefined ? pose[k] : base[k];
    salida[k] = Array.isArray(v) ? [...v] : v;
  }
  return salida;
}

/** Pose intermedia entre la `i` y la siguiente de la lista (circular), con `t` de 0 a 1 ya suavizado. */
export function poseEntre(figura, i, t) {
  const n = figura.poses.length;
  const a = poseCompleta(figura.vista, figura.poses[i % n]);
  const b = poseCompleta(figura.vista, figura.poses[(i + 1) % n]);
  const salida = {};
  for (const k of Object.keys(a)) salida[k] = mezclar(a[k], b[k], t);
  salida.ancla = figura.ancla ?? -1;
  return salida;
}

export const T_PAUSA = 700;
export const T_MOVIMIENTO = 1100;

/** En qué punto del bucle está la figura a los `ms` milisegundos: la pose de partida, cuánto avanzó hacia la siguiente y el rótulo. */
export function enBucle(figura, ms) {
  const n = figura.poses.length;
  const tramo = T_PAUSA + T_MOVIMIENTO;
  const m = ((ms % (tramo * n)) + tramo * n) % (tramo * n);
  const i = Math.floor(m / tramo);
  const local = m - i * tramo;
  const t = local < T_PAUSA ? 0 : suave((local - T_PAUSA) / T_MOVIMIENTO);
  const rotulo = t < 0.5 ? i : (i + 1) % n;
  return { i, t, rotulo };
}

function pie(tobillo, theta) {
  const f = [Math.cos(rad(theta)), Math.sin(rad(theta))];
  const d = [-Math.sin(rad(theta)), Math.cos(rad(theta))];
  const suela = [tobillo[0] + LARGO.suela * d[0], tobillo[1] + LARGO.suela * d[1]];
  return {
    tobillo, talon: [suela[0] - LARGO.talon * f[0], suela[1] - LARGO.talon * f[1]],
    punta: [suela[0] + LARGO.pie * f[0], suela[1] + LARGO.pie * f[1]], suela: [suela[0] + 3 * f[0], suela[1] + 3 * f[1]],
  };
}

const sumar = (p, v, k = 1) => [p[0] + v[0] * k, p[1] + v[1] * k];
const dir = (g) => [Math.sin(rad(g)), Math.cos(rad(g))];

function armarPerfil(p) {
  // Piernas relativas a la cadera, para ubicar la cadera después según el apoyo en el suelo.
  const piernas = [0, 1].map((i) => {
    const rodilla = sumar([0, 0], dir(p.cadera[i]), LARGO.muslo);
    const s = p.cadera[i] - p.rodilla[i];
    const tobillo = sumar(rodilla, dir(s), LARGO.pierna);
    return { rodilla, tobillo, ...pie(tobillo, -s + p.pie[i]) };
  });
  const baja = Math.max(...piernas.map((l) => Math.max(l.talon[1], l.punta[1])));
  const yContacto = SUELO - baja;
  const yFija = SUELO - LARGO.suela - LARGO.pierna - p.elev;
  const y = lerp(yContacto, yFija, p.fija);
  // Con `ancla` (0 o 1) la cadera se ubica para que el tobillo de esa pierna quede quieto: el pie se queda plantado y el cuerpo se mueve sobre él.
  const x = CX + p.dx - (p.ancla >= 0 ? piernas[p.ancla].tobillo[0] : 0);
  const cadera = [x, y];
  const t = p.tronco;
  const hombro = sumar(cadera, [Math.sin(rad(t)), -Math.cos(rad(t))], LARGO.tronco);
  const dirCuello = [Math.sin(rad(t + p.cabeza)), -Math.cos(rad(t + p.cabeza))];
  const baseCabeza = sumar(hombro, dirCuello, LARGO.cuello);
  const centro = sumar(sumar(baseCabeza, dirCuello, LARGO.cabeza), [p.cabezaDx, 0]);
  const lado = (i) => {
    const l = piernas[i];
    const abs = (v) => [cadera[0] + v[0], cadera[1] + v[1]];
    const rodilla = abs(l.rodilla), tobillo = abs(l.tobillo);
    const mover = (v) => abs(v);
    const codo = sumar(hombro, dir(p.hombro[i]), LARGO.brazo);
    const mano = sumar(codo, dir(p.hombro[i] + p.codo[i]), LARGO.antebrazo);
    return {
      cadera, rodilla, tobillo, talon: mover(l.talon), punta: mover(l.punta), suela: mover(l.suela),
      hombro, codo, mano,
    };
  };
  return { vista: "perfil", cerca: lado(0), lejos: lado(1), cadera, hombro, cabeza: { cx: centro[0], cy: centro[1], r: LARGO.cabeza }, cuello: [hombro, sumar(centro, dirCuello, -LARGO.cabeza)], mirada: 1 };
}

function armarFrente(p) {
  const lado = (i) => {
    const sg = i === 0 ? 1 : -1;
    const a = sg * p.cadera[i];
    const proy = Math.cos(rad(p.flex[i]));
    const proy2 = Math.cos(rad(p.flex[i] - p.rodilla[i]));
    const cadera = [CX + p.dx + sg * LARGO.caderas, 0];
    const rodilla = sumar(cadera, dir(a), LARGO.muslo * proy);
    const tobillo = sumar(rodilla, dir(a), LARGO.pierna * proy2);
    return { sg, cadera, rodilla, tobillo, suela: [tobillo[0], tobillo[1] + LARGO.suela] };
  };
  const piernas = [lado(0), lado(1)];
  const baja = Math.max(...piernas.map((l) => l.suela[1]));
  const y = SUELO - baja;
  const ajustar = (l) => ({ ...l, cadera: [l.cadera[0], l.cadera[1] + y], rodilla: [l.rodilla[0], l.rodilla[1] + y], tobillo: [l.tobillo[0], l.tobillo[1] + y], suela: [l.suela[0], l.suela[1] + y] });
  const [d, z] = piernas.map(ajustar);
  const centroCadera = [CX + p.dx, y];
  const hombroC = [CX + p.dx, y - LARGO.tronco];
  const brazo = (i) => {
    const sg = i === 0 ? 1 : -1;
    const sh = [hombroC[0] + sg * LARGO.hombros * p.ancho, hombroC[1]];
    const codo = sumar(sh, [sg * Math.sin(rad(p.hombro[i])), Math.cos(rad(p.hombro[i]))], LARGO.brazo);
    const mano = sumar(codo, [sg * Math.sin(rad(p.hombro[i] - p.codo[i])), Math.cos(rad(p.hombro[i] - p.codo[i]))], LARGO.antebrazo);
    return { hombro: sh, codo, mano };
  };
  const cy = hombroC[1] - LARGO.cuello - LARGO.cabeza;
  return {
    vista: "frente", derecha: d, izquierda: z, brazoD: brazo(0), brazoI: brazo(1), cadera: centroCadera, hombro: hombroC,
    cabeza: { cx: hombroC[0], cy, r: LARGO.cabeza }, cuello: [hombroC, [hombroC[0], cy + LARGO.cabeza]], giro: p.giro,
  };
}

/** Las articulaciones de una pose, ya con coordenadas del lienzo (ANCHO × ALTO). */
export function armar(vista, pose) {
  return vista === "frente" ? armarFrente(pose) : armarPerfil(pose);
}

const r1 = (n) => Math.round(n * 10) / 10;
const ruta = (...puntos) => puntos.map((q, i) => `${i ? "L" : "M"}${r1(q[0])} ${r1(q[1])}`).join(" ");

/**
 * Trazos listos para dibujar: `lejos` (detrás, atenuado) y `cerca`, cada uno una lista de rutas SVG, más las articulaciones,
 * la cabeza y la nariz. `dx` desplaza todo lo dibujado (centrado de la figura).
 */
export function trazos(vista, pose, dx = 0) {
  const e = armar(vista, pose);
  const mover = (q) => [q[0] + dx, q[1]];
  const R = (...ps) => ruta(...ps.map(mover));
  const lejos = [], cerca = [], puntos = [];
  const punto = (q, lejano) => { const m = mover(q); puntos.push({ x: r1(m[0]), y: r1(m[1]), lejos: Boolean(lejano) }); };
  let nariz = "";
  if (e.vista === "perfil") {
    for (const [l, lista, lejano] of [[e.lejos, lejos, true], [e.cerca, cerca, false]]) {
      lista.push(R(l.cadera, l.rodilla, l.tobillo), R(l.tobillo, l.suela), R(l.talon, l.punta));
      lista.push(R(l.hombro, l.codo, l.mano));
      punto(l.rodilla, lejano); punto(l.codo, lejano);
    }
    cerca.push(R(e.cadera, e.hombro), R(e.cuello[0], e.cuello[1]));
    punto(e.cadera); punto(e.hombro);
    const c = e.cabeza;
    nariz = R([c.cx + c.r - 1, c.cy - 2], [c.cx + c.r + 4, c.cy + 2], [c.cx + c.r - 1, c.cy + 3]);
  } else {
    for (const l of [e.derecha, e.izquierda]) {
      cerca.push(R(l.cadera, l.rodilla, l.tobillo), R([l.tobillo[0] - 6, l.suela[1]], [l.tobillo[0] + 6, l.suela[1]]));
      punto(l.rodilla);
    }
    cerca.push(R(e.derecha.cadera, e.izquierda.cadera), R(e.cadera, e.hombro), R(e.brazoI.hombro, e.brazoD.hombro), R(e.cuello[0], e.cuello[1]));
    for (const b of [e.brazoD, e.brazoI]) { cerca.push(R(b.hombro, b.codo, b.mano)); punto(b.codo); }
    punto(e.cadera); punto(e.hombro);
    const c = e.cabeza;
    const nx = c.cx + e.giro * c.r * 0.7;
    nariz = R([nx, c.cy - 1], [nx + (e.giro >= 0 ? 1 : -1) * 1.5, c.cy + 3], [nx - 1.5, c.cy + 3]);
  }
  const c = e.cabeza;
  return { lejos, cerca, puntos, cabeza: { cx: r1(c.cx + dx), cy: r1(c.cy), r: c.r }, nariz };
}

/** Desplazamiento horizontal que centra la figura en el lienzo, mirando todas las poses de su ciclo. */
export function centrado(figura) {
  let min = Infinity, max = -Infinity;
  const n = figura.poses.length;
  for (let i = 0; i < n; i++) {
    for (const t of [0, 0.25, 0.5, 0.75]) {
      const e = armar(figura.vista, poseEntre(figura, i, t));
      const xs = [];
      const recoger = (o) => { for (const v of Object.values(o)) if (Array.isArray(v) && typeof v[0] === "number") xs.push(v[0]); };
      for (const v of Object.values(e)) if (v && typeof v === "object" && !Array.isArray(v)) recoger(v);
      xs.push(e.cabeza.cx - e.cabeza.r, e.cabeza.cx + e.cabeza.r);
      min = Math.min(min, ...xs); max = Math.max(max, ...xs);
    }
  }
  return r1(CX - (min + max) / 2);
}

/** Cabeza de una flecha en (x2, y2) que viene de (x1, y1). */
function puntaDeFlecha(x1, y1, x2, y2) {
  const a = Math.atan2(y2 - y1, x2 - x1);
  const p = (g, l) => [x2 - l * Math.cos(a + g), y2 - l * Math.sin(a + g)];
  const [a1, a2] = [p(0.5, 9), p(-0.5, 9)];
  return `M${r1(a1[0])} ${r1(a1[1])} L${r1(x2)} ${r1(y2)} L${r1(a2[0])} ${r1(a2[1])}`;
}

/**
 * Lo que rodea a la figura y no se mueve: la silla, el escalón, las flechas de dirección y el ocho. Las coordenadas del archivo de
 * datos son las del lienzo antes de centrar; `dx` las corre igual que a la figura.
 */
export function decorado(figura, dx = 0) {
  const pose0 = armar(figura.vista, poseEntre(figura, 0, 0));
  const salida = { silla: [], escalon: null, flechas: [], ocho: null };
  if (figura.silla) {
    const y = pose0.cadera[1] + 7, x = pose0.cadera[0] + dx;
    salida.silla = [`M${r1(x - 24)} ${r1(y - 58)} L${r1(x - 24)} ${r1(SUELO)}`, `M${r1(x - 24)} ${r1(y)} L${r1(x + 32)} ${r1(y)}`, `M${r1(x + 30)} ${r1(y)} L${r1(x + 30)} ${r1(SUELO)}`];
  }
  if (figura.escalon) {
    const e = figura.escalon;
    salida.escalon = { x: r1(e.x + dx), y: SUELO - e.alto, ancho: e.ancho, alto: e.alto };
  }
  for (const [x1, y1, x2, y2] of figura.flechas || []) {
    salida.flechas.push({ linea: `M${r1(x1 + dx)} ${r1(y1)} L${r1(x2 + dx)} ${r1(y2)}`, punta: puntaDeFlecha(x1 + dx, y1, x2 + dx, y2) });
  }
  if (figura.ocho) salida.ocho = `M${165 + dx} 34 C${156 + dx} 20 ${142 + dx} 20 ${142 + dx} 34 S${156 + dx} 48 ${165 + dx} 34 S${188 + dx} 48 ${188 + dx} 34 S${174 + dx} 20 ${165 + dx} 34 Z`;
  return salida;
}
