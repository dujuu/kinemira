/*
 * Esqueleto de la persona mayor: un trazo simple sobre su propia imagen, para que vea que la camara la ve y si lo hace bien.
 *
 * Es la version reducida del dibujo del kinesiologo (front/src/overlay.js): solo los segmentos del ejercicio, gruesos, sin angulos,
 * sin arcos ni semaforos. El color dice todo: verde = va bien, ambar = hay que ajustar algo, azul = todavia no cuenta.
 * El canvas va espejado igual que el video (CSS), asi que se dibuja en las mismas coordenadas del video.
 */
(function (raiz) {
  "use strict";

  const VISIBILIDAD_MINIMA = 0.5;
  const COLORES = { bien: "#1fb35a", ajustar: "#f5a400", espera: "#6f8dff" };

  // Segmentos que importan en cada ejercicio (indices de articulaciones del cuerpo, de 0 a 32).
  const SEGMENTOS = {
    squat: [[11, 23], [12, 24], [23, 25], [24, 26], [25, 27], [26, 28]],
    sit_to_stand: [[11, 23], [12, 24], [23, 25], [24, 26], [25, 27], [26, 28]],
    knee_extension: [[23, 25], [24, 26], [25, 27], [26, 28]],
    pushup: [[11, 13], [13, 15], [12, 14], [14, 16], [11, 12]],
    ankle_pump: [[25, 27], [26, 28], [27, 31], [28, 32]],
    knee_flexion: [[23, 25], [24, 26], [25, 27], [26, 28]],
    heel_raise: [[25, 27], [26, 28], [27, 29], [28, 30], [29, 31], [30, 32]],
    toe_raise: [[25, 27], [26, 28], [27, 29], [28, 30], [29, 31], [30, 32]],
    knee_bend: [[23, 25], [24, 26], [25, 27], [26, 28]],
    hip_abduction: [[23, 25], [24, 26], [25, 27], [26, 28], [23, 24]],
    head_turn: [[11, 12], [7, 0], [8, 0]],
    neck_retraction: [[7, 11], [8, 12], [11, 23], [12, 24]],
    back_extension: [[11, 23], [12, 24], [23, 25], [24, 26]],
    trunk_rotation: [[11, 12], [11, 23], [12, 24], [23, 24]],
    tandem_stand: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    one_leg_stand: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    side_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    walk_backward: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    tandem_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    tandem_walk_backward: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    heel_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    toe_walk: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
    figure_eight: [[11, 12], [11, 23], [12, 24], [23, 24], [7, 0], [8, 0]],
    stair_step: [[23, 25], [25, 27], [24, 26], [26, 28]],
    walking_plan: [[23, 25], [25, 27], [24, 26], [26, 28], [23, 24]],
  };
  const PREDETERMINADO = [[11, 12], [11, 23], [12, 24], [23, 24], [23, 25], [24, 26], [25, 27], [26, 28], [11, 13], [13, 15], [12, 14], [14, 16]];

  function colorDe(datos) {
    if (datos.alerta_forma) return COLORES.ajustar;
    if (datos.estado_sesion === "contando") return COLORES.bien;
    return COLORES.espera;
  }

  class Esqueleto {
    constructor(canvas, video) {
      this.canvas = canvas;
      this.video = video;
      this.ctx = canvas ? canvas.getContext("2d") : null;
    }

    limpiar() {
      if (!this.ctx) return;
      this.ctx.setTransform(1, 0, 0, 1, 0, 0);
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    }

    // El video se muestra con proporcion propia; el canvas toma el mismo tamano en pantalla y en pixeles fisicos.
    _ajustar() {
      const dpr = window.devicePixelRatio || 1;
      const w = this.canvas.clientWidth;
      const h = this.canvas.clientHeight;
      if (!w || !h) return null;
      const fw = Math.round(w * dpr);
      const fh = Math.round(h * dpr);
      if (this.canvas.width !== fw || this.canvas.height !== fh) { this.canvas.width = fw; this.canvas.height = fh; }
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      // El video se ajusta con `object-fit: contain`: si su proporcion no es la del recuadro quedan bandas. El trazo
      // replica esa geometria (la misma cuenta de front/src/overlay.js) o quedaria corrido respecto del cuerpo.
      const vw = this.video && this.video.videoWidth;
      const vh = this.video && this.video.videoHeight;
      if (!vw || !vh) return { w, h, x: 0, y: 0, ancho: w, alto: h };
      const escala = Math.min(w / vw, h / vh);
      const ancho = vw * escala;
      const alto = vh * escala;
      return { w, h, x: (w - ancho) / 2, y: (h - alto) / 2, ancho, alto };
    }

    /** `datos`: un cuadro del motor (con `landmarks`, `estado_sesion`, `alerta_forma`); `tipo`: el ejercicio que se mide. */
    dibujar(datos, tipo) {
      if (!this.ctx) return;
      const medidas = this._ajustar();
      if (!medidas) return;
      this.ctx.clearRect(0, 0, medidas.w, medidas.h);
      const puntos = datos && datos.landmarks;
      if (!puntos) return;

      const visible = (i) => puntos[i] && puntos[i][2] >= VISIBILIDAD_MINIMA;
      const xy = (i) => ({ x: medidas.x + puntos[i][0] * medidas.ancho, y: medidas.y + puntos[i][1] * medidas.alto });
      const color = colorDe(datos);
      const grosor = Math.max(8, medidas.ancho * 0.02);
      const ctx = this.ctx;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";

      // Trazo en dos pasadas: un borde oscuro por debajo para que se vea sobre cualquier fondo (ropa clara, pared blanca).
      const segmentos = (SEGMENTOS[tipo] || PREDETERMINADO).filter(([a, b]) => visible(a) && visible(b));
      [["rgba(20,24,47,.75)", grosor + 6], [color, grosor]].forEach(([estilo, ancho]) => {
        ctx.strokeStyle = estilo;
        ctx.lineWidth = ancho;
        segmentos.forEach(([a, b]) => {
          const pa = xy(a);
          const pb = xy(b);
          ctx.beginPath();
          ctx.moveTo(pa.x, pa.y);
          ctx.lineTo(pb.x, pb.y);
          ctx.stroke();
        });
      });

      // Puntos en las articulaciones de esos segmentos.
      const articulaciones = new Set(segmentos.flat());
      articulaciones.forEach((i) => {
        const p = xy(i);
        ctx.beginPath();
        ctx.arc(p.x, p.y, grosor * 0.8, 0, 2 * Math.PI);
        ctx.fillStyle = "#ffffff";
        ctx.fill();
        ctx.lineWidth = 4;
        ctx.strokeStyle = color;
        ctx.stroke();
      });
    }
  }

  raiz.Kinemira = raiz.Kinemira || {};
  raiz.Kinemira.Esqueleto = Esqueleto;
})(window);
