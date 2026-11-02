<!--
  Modal de confirmación reutilizable (UNO por página, no uno por fila). Reemplaza al macro confirm_modal de components/confirm_modal.html.
  Cada botón que lo abre es un <button type="button" data-confirm-target="#id" data-confirm-title/-body/-action/-label>: lo resuelve
  static/js/ui.js (foco inicial en «Cancelar», Esc y clic fuera cancelan, foco vuelve al disparador, «Procesando...» al enviar).
  El token CSRF se pone siempre. estilo: 'danger' | 'primary'. El cuerpo puede venir como prop o como slot.
-->
<script setup>
import { inject } from "vue";

defineProps({
  id: { type: String, required: true },
  titulo: { type: String, required: true },
  cuerpo: { type: String, default: null },
  confirmarEtiqueta: { type: String, default: "Confirmar" },
  confirmarEstilo: { type: String, default: "primary" },
  cancelarEtiqueta: { type: String, default: "Cancelar" },
  formAction: { type: String, default: "" },
  metodo: { type: String, default: "post" },
  camposOcultos: { type: Object, default: () => ({}) },
});
const pagina = inject("pagina");
</script>

<template>
  <div class="modal fade gt-modal" :id="id" tabindex="-1" role="dialog" aria-modal="true" :aria-labelledby="`${id}-titulo`"
       :aria-describedby="`${id}-cuerpo`" aria-hidden="true" data-confirm-modal>
    <div class="modal-dialog modal-dialog-centered">
      <div class="modal-content">
        <form :method="metodo" :action="formAction" data-confirm-form>
          <input type="hidden" name="csrf_token" :value="pagina.csrf">
          <input v-for="(valor, nombre) in camposOcultos" :key="nombre" type="hidden" :name="nombre" :value="valor">
          <div class="modal-header">
            <h2 class="modal-title" :id="`${id}-titulo`" data-confirm-title>{{ titulo }}</h2>
            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
          </div>
          <div class="modal-body" :id="`${id}-cuerpo`" data-confirm-body><slot>{{ cuerpo }}</slot></div>
          <div class="modal-footer">
            <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal" data-confirm-cancel>{{ cancelarEtiqueta }}</button>
            <button type="submit" :class="['btn', confirmarEstilo === 'danger' ? 'btn-danger' : 'btn-primary']" data-confirm-submit>{{ confirmarEtiqueta }}</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
