<!-- Avatar de iniciales (decorativo: el nombre ya se lee en texto contiguo). Reemplaza al macro components/avatar.html. -->
<script setup>
import { computed } from "vue";
import { iniciales, tonoAvatar } from "../lib/avatar.js";

const props = defineProps({ nombre: { type: String, default: "" }, tamano: { type: Number, default: 36 } });
const texto = computed(() => iniciales(props.nombre));
const tono = computed(() => tonoAvatar(props.nombre));
</script>

<template>
  <span :class="['gt-avatar', `gt-avatar--${tamano}`, `gt-avatar--tono-${tono}`]" aria-hidden="true">{{ texto }}</span>
</template>
