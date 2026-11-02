<!--
  Modal de resultado de lectura única (p. ej. contraseña temporal o código de acceso; cierre solo explícito). Reemplaza al macro
  modal_resultado. Se abre solo al cargar (data-autoshow), sin cierre por Esc ni por clic en el fondo; el valor tiene botón «Copiar» y
  se borra del DOM al cerrar. La vista que lo muestra debe enviar Cache-Control: no-store.
-->
<script setup>
defineProps({
  id: { type: String, required: true },
  titulo: { type: String, required: true },
  valor: { type: String, default: null },
  valorEtiqueta: { type: String, default: "Valor" },
  cerrarEtiqueta: { type: String, default: "Cerrar" },
  copiarEtiqueta: { type: String, default: "Copiar" },
});
</script>

<template>
  <div class="modal fade gt-modal" :id="id" tabindex="-1" role="dialog" aria-modal="true" :aria-labelledby="`${id}-titulo`"
       :aria-describedby="`${id}-cuerpo`" aria-hidden="true" data-bs-backdrop="static" data-bs-keyboard="false" data-autoshow data-clear-on-close>
    <div class="modal-dialog modal-dialog-centered">
      <div class="modal-content">
        <div class="modal-header">
          <h2 class="modal-title" :id="`${id}-titulo`">{{ titulo }}</h2>
          <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
        </div>
        <div class="modal-body" :id="`${id}-cuerpo`">
          <slot />
          <template v-if="valor">
            <div class="gt-modal__secret">
              <span class="visually-hidden">{{ valorEtiqueta }}: </span><span class="gt-modal__secret-value" :id="`${id}-valor`" data-secret>{{ valor }}</span>
              <button type="button" class="btn btn-outline-secondary" :data-copy-target="`#${id}-valor`" :data-copy-label="copiarEtiqueta">{{ copiarEtiqueta }}</button>
            </div>
            <p class="visually-hidden" role="status" aria-live="polite" data-copy-status></p>
          </template>
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-primary" data-bs-dismiss="modal">{{ cerrarEtiqueta }}</button>
        </div>
      </div>
    </div>
  </div>
</template>
