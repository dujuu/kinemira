<!-- Modales de confirmación compartidos por el listado y la edición de usuarios (uno por acción, reutilizado por fila). -->
<script setup>
import ModalConfirmar from "./ModalConfirmar.vue";
</script>

<template>
  <ModalConfirmar id="confirmar-desactivar" titulo="¿Desactivar usuario?"
                  cuerpo="La persona no podrá iniciar sesión. Sus pacientes y sesiones se conservan. Puedes reactivar la cuenta cuando quieras."
                  confirmar-etiqueta="Desactivar" confirmar-estilo="danger" />
  <ModalConfirmar id="confirmar-reactivar" titulo="¿Reactivar usuario?" cuerpo="La persona podrá volver a iniciar sesión con su contraseña actual."
                  confirmar-etiqueta="Reactivar" confirmar-estilo="primary" />
  <ModalConfirmar id="confirmar-restablecer" titulo="¿Restablecer la contraseña?"
                  cuerpo="Se creará una contraseña temporal y la actual dejará de funcionar. Se mostrará una sola vez."
                  confirmar-etiqueta="Restablecer" confirmar-estilo="primary" />
</template>
