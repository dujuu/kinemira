<!-- Quién, cuándo y por qué se anuló una observación o una evaluación. -->
<script setup>
import { fechaHora } from "../../lib/formato.js";

defineProps({ anulada: { type: Object, required: true } });
</script>

<template>
  <span class="gt-text-muted d-block"><strong>Anulada</strong> por {{ anulada.quien }} el {{ fechaHora(anulada.fecha) }}: {{ anulada.motivo }}</span>
</template>
