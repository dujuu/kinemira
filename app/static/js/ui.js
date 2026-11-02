/*
 * ui.js - Script único de interacciones de UI (sin dependencias, null-safe).
 * Funciones: autodescarte de flash success (10 s, vía data-autodismiss), modal de confirmación
 * (data-confirm-*), mostrar/ocultar contraseña (data-toggle-password),
 * botones con estado de carga (data-loading-text), copiar valor
 * (data-copy-target), modal de resultado (data-autoshow), Esc en menú móvil.
 * Nada falla si el elemento o Bootstrap no existen.
 */
(function () {
  'use strict';

  var doc = document;
  var reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function qs(sel, root) {
    try { return (root || doc).querySelector(sel); } catch (e) { return null; }
  }
  function qsa(sel, root) {
    try { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); } catch (e) { return []; }
  }
  function bs() { return window.bootstrap || null; }

  /* ---------- Flash: autodescarte ---------- */
  function dismissAlert(el) {
    if (!el || !el.parentNode) { return; }
    var b = bs();
    if (!reducedMotion && b && b.Alert) {
      try { b.Alert.getOrCreateInstance(el).close(); return; } catch (e) { /* cae a remove */ }
    }
    el.parentNode.removeChild(el);
  }

  function setupAutodismiss(el) {
    var ms = parseInt(el.getAttribute('data-autodismiss'), 10);
    if (!ms || el.__gtTimer !== undefined) { return; }
    var remaining = ms;
    var started = 0;
    function start() {
      started = Date.now();
      el.__gtTimer = window.setTimeout(function () { dismissAlert(el); }, remaining);
    }
    function pause() {
      if (el.__gtTimer) {
        window.clearTimeout(el.__gtTimer);
        el.__gtTimer = 0;
        remaining -= Date.now() - started;
      }
    }
    function resume() { if (!el.__gtTimer && remaining > 0) { start(); } }
    el.addEventListener('mouseenter', pause);
    el.addEventListener('mouseleave', resume);
    el.addEventListener('focusin', pause);
    el.addEventListener('focusout', resume);
    start();
  }

  /* ---------- Mostrar/ocultar contraseña ---------- */
  function togglePassword(btn) {
    var input = doc.getElementById(btn.getAttribute('data-toggle-password'));
    if (!input) { return; }
    var show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    btn.setAttribute('aria-pressed', show ? 'true' : 'false');
    btn.classList.toggle('active', show);
  }

  /* ---------- Modal de confirmación ---------- */
  function openConfirm(trigger) {
    var modal = qs(trigger.getAttribute('data-confirm-target'));
    var b = bs();
    if (!modal || !b || !b.Modal) { return; }
    var t = qs('[data-confirm-title]', modal);
    var body = qs('[data-confirm-body]', modal);
    var form = qs('[data-confirm-form]', modal);
    var submit = qs('[data-confirm-submit]', modal);
    var v;
    if ((v = trigger.getAttribute('data-confirm-title')) !== null && t) { t.textContent = v; }
    if ((v = trigger.getAttribute('data-confirm-body')) !== null && body) { body.textContent = v; }
    if ((v = trigger.getAttribute('data-confirm-action')) !== null && form) { form.setAttribute('action', v); }
    if ((v = trigger.getAttribute('data-confirm-label')) !== null && submit) {
      submit.textContent = v;
      submit.setAttribute('data-original-label', v);
    }
    modal.__gtTrigger = trigger;
    b.Modal.getOrCreateInstance(modal).show();
  }

  function setBusy(btn, text) {
    if (!btn || btn.getAttribute('aria-busy') === 'true') { return; }
    btn.setAttribute('data-original-label', btn.textContent);
    btn.setAttribute('aria-busy', 'true');
    btn.disabled = true;
    btn.textContent = text;
  }
  function clearBusy(btn) {
    if (!btn || btn.getAttribute('aria-busy') !== 'true') { return; }
    btn.removeAttribute('aria-busy');
    btn.disabled = false;
    btn.textContent = btn.getAttribute('data-original-label') || btn.textContent;
  }

  function setupModal(modal) {
    // Idempotente: las pantallas de Vue vuelven a llamar a init() cada vez que dibujan, y no deben duplicar los escuchadores.
    if (modal.__gtListo) { return; }
    modal.__gtListo = true;
    var form = qs('[data-confirm-form]', modal);
    if (form) {
      form.addEventListener('submit', function () {
        var submit = qs('[data-confirm-submit]', modal);
        modal.setAttribute('data-submitting', 'true');
        // Diferido para no cancelar el envío al deshabilitar el botón.
        window.setTimeout(function () { setBusy(submit, 'Procesando...'); }, 0);
      });
    }
    modal.addEventListener('hide.bs.modal', function (e) {
      if (modal.getAttribute('data-submitting') === 'true') { e.preventDefault(); }
    });
    modal.addEventListener('shown.bs.modal', function () {
      var cancel = qs('[data-confirm-cancel]', modal);
      if (cancel) { cancel.focus(); }
    });
    modal.addEventListener('hidden.bs.modal', function () {
      if (modal.__gtTrigger && modal.__gtTrigger.focus) { modal.__gtTrigger.focus(); }
      if (modal.hasAttribute('data-clear-on-close')) {
        qsa('[data-secret]', modal).forEach(function (n) { n.textContent = ''; });
      }
    });
  }

  /* ---------- Copiar al portapapeles ---------- */
  function copyValue(btn) {
    var src = qs(btn.getAttribute('data-copy-target'));
    if (!src) { return; }
    var text = src.textContent.trim();
    var status = qs('[data-copy-status]', btn.closest('.modal') || doc);
    var original = btn.getAttribute('data-copy-label') || btn.textContent;
    function done() {
      btn.textContent = 'Copiado';
      if (status) { status.textContent = 'Contraseña copiada al portapapeles.'; }
      window.setTimeout(function () {
        btn.textContent = original;
        if (status) { status.textContent = ''; }
      }, 3000);
    }
    function manual() {
      try {
        var sel = doc.getSelection();
        if (sel && sel.selectAllChildren) { sel.selectAllChildren(src); }
      } catch (e) { /* sin selección */ }
      if (status) {
        status.textContent = 'No se pudo copiar. Selecciona la contraseña y cópiala con Ctrl+C.';
      }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, manual);
    } else {
      manual();
    }
  }

  /* ---------- Delegación de clics ---------- */
  doc.addEventListener('click', function (e) {
    var el = e.target && e.target.closest ? e.target : null;
    if (!el) { return; }
    var t;
    if ((t = el.closest('[data-toggle-password]'))) { togglePassword(t); return; }
    if ((t = el.closest('[data-confirm-target]'))) { openConfirm(t); return; }
    if ((t = el.closest('[data-copy-target]'))) { copyValue(t); }
  });

  /* ---------- Botones con estado de carga ---------- */
  doc.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form || !form.querySelector) { return; }
    var btn = form.querySelector('button[data-loading-text]');
    if (btn) {
      window.setTimeout(function () { setBusy(btn, btn.getAttribute('data-loading-text')); }, 0);
    }
  });

  // Restaura botones si la página vuelve desde la caché (atrás/adelante).
  window.addEventListener('pageshow', function (e) {
    if (!e.persisted) { return; }
    qsa('[aria-busy="true"]').forEach(clearBusy);
    qsa('[data-submitting]').forEach(function (m) { m.removeAttribute('data-submitting'); });
  });

  /* ---------- Menú móvil: Esc cierra y devuelve el foco ---------- */
  doc.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') { return; }
    var menu = qs('[data-nav-collapse].show');
    var b = bs();
    if (!menu || !b || !b.Collapse) { return; }
    b.Collapse.getOrCreateInstance(menu, { toggle: false }).hide();
    var toggler = qs('[data-bs-target="#' + menu.id + '"]');
    if (toggler) { toggler.focus(); }
  });

  /* ---------- Inicialización ---------- */
  function init() {
    qsa('.alert[data-autodismiss]').forEach(setupAutodismiss);
    qsa('[data-confirm-modal], [data-autoshow]').forEach(setupModal);
    var invalido = qs('[aria-invalid="true"]');
    if (invalido && invalido.focus) { invalido.focus(); }
    var b = bs();
    if (b && b.Modal) {
      qsa('[data-autoshow]').forEach(function (m) {
        if (!m.__gtMostrado) { m.__gtMostrado = true; b.Modal.getOrCreateInstance(m).show(); }
      });
    }
  }

  // Las pantallas de Vue dibujan después de DOMContentLoaded: llaman a GtUi.init() sobre lo que acaban de pintar.
  window.GtUi = { init: init };

  if (doc.readyState === 'loading') {
    doc.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
