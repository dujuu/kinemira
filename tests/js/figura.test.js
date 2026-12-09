// Pruebas del motor de figuras de demostración (front/src/lib/figura.js): puro, sin navegador. Es un módulo ES; se carga con import().
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const RAIZ = path.join(__dirname, "..", "..", "front", "src", "lib");
const DATOS = JSON.parse(fs.readFileSync(path.join(RAIZ, "figuras.json"), "utf8"));
const cargar = () => import(pathToFileURL(path.join(RAIZ, "figura.js")).href);

const tramos = (f, M, i, t) => M.armar(f.vista, M.poseEntre(f, i, t));
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

test("hay una figura por cada ejercicio con 2 poses o más, vista válida y rótulos", () => {
  assert.equal(Object.keys(DATOS).length, 25);  // 23 de Otago + sentadilla y flexión
  for (const [clave, f] of Object.entries(DATOS)) {
    assert.ok(["perfil", "frente"].includes(f.vista), clave);
    assert.ok(f.poses.length >= 2, clave);
    assert.equal(f.rotulos.length, f.poses.length, `${clave}: un rótulo por pose`);
  }
});

test("en cada cuadro del bucle todo es finito, cabe en el lienzo y los pies no se hunden en el suelo", async () => {
  const M = await cargar();
  for (const [clave, f] of Object.entries(DATOS)) {
    const dx = M.centrado(f);
    for (let i = 0; i < f.poses.length; i++) {
      for (const t of [0, 0.3, 0.6, 1]) {
        const pose = M.poseEntre(f, i, t);
        const tr = M.trazos(f.vista, pose, dx);
        const e = M.armar(f.vista, pose);
        const puntos = [...tr.puntos.map((p) => [p.x, p.y]), [tr.cabeza.cx, tr.cabeza.cy]];
        for (const [x, y] of puntos) {
          assert.ok(Number.isFinite(x) && Number.isFinite(y), `${clave}: valor no finito`);
          assert.ok(x > 0 && x < M.ANCHO && y > 0 && y < M.ALTO, `${clave} pose ${i} t=${t}: fuera del lienzo (${x}, ${y})`);
        }
        const suelas = f.vista === "perfil" ? [e.cerca, e.lejos].flatMap((l) => [l.talon, l.punta]) : [e.derecha.suela, e.izquierda.suela];
        for (const s of suelas) assert.ok(s[1] <= M.SUELO + 0.01, `${clave}: pie bajo el suelo (${s[1]})`);
        assert.ok(Math.max(...suelas.map((s) => s[1])) >= M.SUELO - 0.01 || pose.fija > 0, `${clave}: ningún pie toca el suelo`);
      }
    }
  }
});

test("los huesos no cambian de largo entre poses (perfil)", async () => {
  const M = await cargar();
  for (const [clave, f] of Object.entries(DATOS)) {
    if (f.vista !== "perfil") continue;
    for (let i = 0; i < f.poses.length; i++) {
      for (const t of [0, 0.5, 1]) {
        const e = tramos(f, M, i, t);
        for (const l of [e.cerca, e.lejos]) {
          assert.ok(Math.abs(dist(l.cadera, l.rodilla) - M.LARGO.muslo) < 0.01, `${clave}: muslo`);
          assert.ok(Math.abs(dist(l.rodilla, l.tobillo) - M.LARGO.pierna) < 0.01, `${clave}: pierna`);
          assert.ok(Math.abs(dist(l.hombro, l.codo) - M.LARGO.brazo) < 0.01, `${clave}: brazo`);
          assert.ok(Math.abs(dist(l.codo, l.mano) - M.LARGO.antebrazo) < 0.01, `${clave}: antebrazo`);
        }
        assert.ok(Math.abs(dist(e.cadera, e.hombro) - M.LARGO.tronco) < 0.01, `${clave}: tronco`);
      }
    }
  }
});

test("la pose de inicio y la de llegada son distintas en todos los ejercicios", async () => {
  const M = await cargar();
  for (const [clave, f] of Object.entries(DATOS)) {
    const a = JSON.stringify(M.trazos(f.vista, M.poseEntre(f, 0, 0)));
    const b = JSON.stringify(M.trazos(f.vista, M.poseEntre(f, 0, 1)));
    assert.notEqual(a, b, `${clave}: las dos poses se dibujan igual`);
  }
});

test("enBucle recorre las poses y se queda quieto en cada una", async () => {
  const M = await cargar();
  const f = DATOS.heel_raise;
  assert.deepEqual(M.enBucle(f, 0), { i: 0, t: 0, rotulo: 0 });
  assert.equal(M.enBucle(f, M.T_PAUSA - 1).t, 0);
  const mitad = M.enBucle(f, M.T_PAUSA + M.T_MOVIMIENTO / 2);
  assert.ok(mitad.t > 0.4 && mitad.t < 0.6);
  assert.equal(M.enBucle(f, M.T_PAUSA + M.T_MOVIMIENTO + 10).i, 1);
  assert.equal(M.enBucle(f, (M.T_PAUSA + M.T_MOVIMIENTO) * 2).i, 0, "vuelve al inicio");
});

test("el ancla deja el pie quieto mientras el cuerpo se mueve sobre él (levantarse de la silla)", async () => {
  const M = await cargar();
  const f = DATOS.sit_to_stand;
  const x = (t) => tramos(f, M, 0, t).cerca.tobillo[0];
  assert.ok(Math.abs(x(0) - x(0.5)) < 0.01 && Math.abs(x(0) - x(1)) < 0.01);
  assert.ok(tramos(f, M, 0, 1).cadera[1] < tramos(f, M, 0, 0).cadera[1] - 40, "al pararse la cadera sube");
});

test("sentado con los pies en el aire (tobillo, rodilla) la cadera no se mueve", async () => {
  const M = await cargar();
  for (const k of ["ankle_pump", "knee_extension"]) {
    const f = DATOS[k];
    assert.equal(tramos(f, M, 0, 0).cadera[1], tramos(f, M, 0, 1).cadera[1], k);
  }
});

test("el decorado trae lo que el ejercicio pide: silla, escalón, ocho y flechas", async () => {
  const M = await cargar();
  assert.equal(M.decorado(DATOS.sit_to_stand).silla.length, 3);
  assert.ok(M.decorado(DATOS.stair_step).escalon);
  assert.ok(M.decorado(DATOS.figure_eight).ocho);
  assert.equal(M.decorado(DATOS.walk_backward).flechas.length, 1);
  assert.equal(M.decorado(DATOS.heel_raise).silla.length, 0);
});
