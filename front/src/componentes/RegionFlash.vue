<!--
  Región de mensajes flash (una sola por página, id="flash-region"). Reemplaza al macro components/flash.html. Categorías normalizadas:
  success | info | warning | danger ('error' -> danger, el resto -> info). Máx. 3 avisos, el más reciente arriba. role="alert" para
  danger/warning y role="status" para success/info. El autodescarte (success, 10 s) y el cierre los resuelve static/js/ui.js.
-->
<script setup>
import { computed } from "vue";

const props = defineProps({
  mensajes: { type: Array, default: () => [] },
  titulo: { type: String, default: null },
  persistente: { type: Boolean, default: null },
  descartable: { type: Boolean, default: true },
});

const CAT = {
  success: { icono: "fa-solid fa-circle-check", rol: "status", prefijo: "Éxito" },
  info: { icono: "fa-solid fa-circle-info", rol: "status", prefijo: "Información" },
  warning: { icono: "fa-solid fa-triangle-exclamation", rol: "alert", prefijo: "Advertencia" },
  danger: { icono: "fa-solid fa-circle-exclamation", rol: "alert", prefijo: "Error" },
};
const items = computed(() => [...props.mensajes].reverse().slice(0, 3).map((m) => {
  const cat = m.categoria === "error" ? "danger" : (m.categoria in CAT ? m.categoria : "info");
  const autodescartar = props.persistente === null ? cat === "success" : !props.persistente;
  return { ...CAT[cat], cat, autodescartar, texto: m.texto };
}));
</script>

<template>
  <div id="flash-region" class="gt-flash-region">
    <div v-for="(m, i) in items" :key="i" :class="['alert', 'gt-alert', `gt-alert--${m.cat}`, { 'alert-dismissible': descartable }, 'fade', 'show']"
         :role="m.rol" :data-autodismiss="m.autodescartar ? 10000 : undefined">
      <i :class="[m.icono, 'gt-alert__icon']" aria-hidden="true"></i>
      <div class="gt-alert__body">
        <strong v-if="titulo" class="gt-alert__title">{{ titulo }}</strong>
        <span class="visually-hidden">{{ m.prefijo }}: </span>{{ m.texto }}
      </div>
      <button v-if="descartable" type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Cerrar mensaje"></button>
    </div>
  </div>
</template>
