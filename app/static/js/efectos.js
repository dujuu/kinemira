/*
 * efectos.js - Detalles de movimiento de las pantallas del profesional (sin dependencias, null-safe).
 *  - Avance de lectura: una línea bajo la barra que crece al bajar por la pantalla (--gt-scroll en <html>).
 *  - Salida de página: al pulsar un enlace interno, el contenido se desvanece mientras llega la pantalla siguiente.
 *  - Una «lupa» sobre el papel de gráfico: la cuadrícula se ilumina alrededor del cursor, con un poco de inercia.
 *  - Los atajos se inclinan hacia el cursor y la escena de inicio se desplaza un poco con él (--rx/--ry, --nx/--ny).
 * Todo se apaga si la persona pidió reducir el movimiento; lo que depende del cursor, además, solo con cursor fino (ratón o lápiz).
 * Todo es decorativo: sin este archivo las pantallas se ven y funcionan igual.
 */
(function () {
  'use strict';

  var mq = window.matchMedia;
  if (!mq || mq('(prefers-reduced-motion: reduce)').matches) { return; }

  var raiz = document.documentElement;

  /* ---------- Avance de lectura ---------- */
  var scrollPendiente = false;
  function medirScroll() {
    scrollPendiente = false;
    var total = raiz.scrollHeight - window.innerHeight;
    raiz.style.setProperty('--gt-scroll', total > 8 ? Math.min(1, Math.max(0, window.scrollY / total)).toFixed(3) : '0');
  }
  window.addEventListener('scroll', function () {
    if (!scrollPendiente) { scrollPendiente = true; window.requestAnimationFrame(medirScroll); }
  }, { passive: true });
  window.addEventListener('resize', medirScroll, { passive: true });

  /* ---------- Salida de página ---------- */
  // Solo se marca el contenido (no se retrasa la navegación): si la siguiente pantalla tarda, la actual ya se está apagando.
  var salida = 0;
  function restaurar() {
    window.clearTimeout(salida);
    var main = document.getElementById('contenido');
    if (main) { main.classList.remove('is-saliendo'); }
  }
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) { return; }
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || (a.target && a.target !== '_self') || a.hasAttribute('download') || a.hasAttribute('data-bs-toggle') || a.getAttribute('role') === 'button') { return; }
    var destino;
    try { destino = new URL(a.href, window.location.href); } catch (err) { return; }
    if (destino.origin !== window.location.origin || (destino.pathname === window.location.pathname && destino.search === window.location.search)) { return; }
    var main = document.getElementById('contenido');
    if (!main) { return; }
    main.classList.add('is-saliendo');
    // Si la navegación no ocurre (descarga, cancelación), el contenido vuelve a su sitio.
    salida = window.setTimeout(restaurar, 4000);
  });
  window.addEventListener('pageshow', restaurar);

  /* ---------- Efectos que siguen al cursor ---------- */
  if (!mq('(hover: hover) and (pointer: fine)').matches) { return; }

  var foco = document.createElement('div');
  foco.className = 'gt-foco';
  foco.setAttribute('aria-hidden', 'true');
  document.body.appendChild(foco);

  var meta = { x: window.innerWidth / 2, y: window.innerHeight / 3 };
  var actual = { x: meta.x, y: meta.y };
  var pendiente = false;

  function pintar() {
    // La lupa «se arrastra» hacia el cursor: movimiento con inercia en vez de pegado al puntero.
    actual.x += (meta.x - actual.x) * 0.16;
    actual.y += (meta.y - actual.y) * 0.16;
    // El cuadro se mueve con transform (sin repintar la pantalla); su cuadrícula se corre en sentido contrario para seguir alineada.
    foco.style.transform = 'translate3d(' + actual.x.toFixed(1) + 'px,' + actual.y.toFixed(1) + 'px,0)';
    foco.style.setProperty('--bx', ((240 - actual.x) % 24).toFixed(1) + 'px');
    foco.style.setProperty('--by', ((240 - actual.y) % 24).toFixed(1) + 'px');
    if (Math.abs(meta.x - actual.x) > 0.5 || Math.abs(meta.y - actual.y) > 0.5) {
      window.requestAnimationFrame(pintar);
    } else { pendiente = false; }
  }
  pintar();

  var escena = null;
  function soltarEscena() {
    if (escena) { escena.style.setProperty('--nx', '0'); escena.style.setProperty('--ny', '0'); escena = null; }
  }

  document.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'touch') { return; }
    meta.x = e.clientX;
    meta.y = e.clientY;
    if (!pendiente) { pendiente = true; window.requestAnimationFrame(pintar); }

    var el = e.target && e.target.closest ? e.target.closest('.gt-tile, .gt-escena') : null;
    if (el !== escena) { soltarEscena(); }
    if (el) {
      var r = el.getBoundingClientRect();
      var x = e.clientX - r.left;
      var y = e.clientY - r.top;
      el.style.setProperty('--mx', x + 'px');
      el.style.setProperty('--my', y + 'px');
      var nx = (x / r.width - 0.5) * 2;
      var ny = (y / r.height - 0.5) * 2;
      if (el.classList.contains('gt-tile')) {
        // Inclinación hacia el cursor: hasta 5° en cada eje
        el.style.setProperty('--ry', (nx * 5).toFixed(2) + 'deg');
        el.style.setProperty('--rx', (-ny * 5).toFixed(2) + 'deg');
      } else {
        escena = el;
        el.style.setProperty('--nx', nx.toFixed(3));
        el.style.setProperty('--ny', ny.toFixed(3));
      }
    }
  }, { passive: true });

  document.addEventListener('pointerleave', soltarEscena);
}());
