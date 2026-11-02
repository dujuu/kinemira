<!--
  Campo de formulario accesible: label visible arriba (sin floating labels), ayuda y error bajo el control, aria-describedby /
  aria-invalid, alto 48 px, texto 16 px. Reemplaza al macro components/form_field.html (los mismos parámetros y marcado).
  tipo: 'text'|'password'|'date'|'number'|'email'|'tel'|'search'|'select'|'textarea'|'radio-group'. El control no es reactivo
  (se envía con el formulario); para password el valor se IGNORA siempre. opciones: [{valor, etiqueta, descripcion}].
-->
<script setup>
import { computed } from "vue";

const props = defineProps({
  nombre: { type: String, required: true },
  etiqueta: { type: String, required: true },
  tipo: { type: String, default: "text" },
  valor: { type: [String, Number, Boolean], default: null },
  error: { type: String, default: null },
  ayuda: { type: String, default: null },
  requerido: { type: Boolean, default: false },
  autocomplete: { type: String, default: null },
  inputmode: { type: String, default: null },
  placeholder: { type: String, default: null },
  maxlength: { type: [Number, String], default: null },
  rows: { type: Number, default: 4 },
  autofocus: { type: Boolean, default: false },
  deshabilitado: { type: Boolean, default: false },
  opciones: { type: Array, default: () => [] },
  mostrarOcultar: { type: Boolean, default: false },
  soloLectura: { type: Boolean, default: false },
  atributos: { type: Object, default: () => ({}) },
  describeCon: { type: String, default: null },
  id: { type: String, default: null },
});

const idControl = computed(() => props.id || props.nombre);
const describedby = computed(() => {
  const ids = [];
  if (props.ayuda) ids.push(`${idControl.value}-ayuda`);
  if (props.describeCon) ids.push(props.describeCon);
  if (props.error) ids.push(`${idControl.value}-error`);
  return ids.join(" ") || undefined;
});
const texto = computed(() => (props.valor === null || props.valor === undefined ? "" : String(props.valor)));
const igual = (v) => props.valor !== null && props.valor !== undefined && String(props.valor) === String(v);
const invalido = computed(() => (props.error ? "true" : undefined));
</script>

<template>
  <div class="gt-field">
    <template v-if="soloLectura">
      <span class="gt-field__label" :id="`${idControl}-label`">{{ etiqueta }}</span>
      <span class="gt-field__readonly" :aria-labelledby="`${idControl}-label`" :aria-describedby="describedby">{{ texto }}</span>
    </template>

    <fieldset v-else-if="tipo === 'radio-group'" :aria-describedby="describedby">
      <legend class="gt-field__label">{{ etiqueta }}<span v-if="requerido" class="gt-field__required" aria-hidden="true">*</span></legend>
      <label v-for="(op, i) in opciones" :key="i" class="gt-radio" :for="`${idControl}-${i + 1}`">
        <input class="form-check-input" type="radio" :name="nombre" :id="`${idControl}-${i + 1}`" :value="op.valor" :checked="igual(op.valor)"
               :required="requerido" :disabled="deshabilitado" :aria-describedby="op.descripcion ? `${idControl}-${i + 1}-desc` : undefined"
               :aria-invalid="invalido">
        <span class="gt-radio__text">
          <span>{{ op.etiqueta }}</span>
          <span v-if="op.descripcion" class="gt-radio__desc" :id="`${idControl}-${i + 1}-desc`">{{ op.descripcion }}</span>
        </span>
      </label>
    </fieldset>

    <template v-else>
      <label class="gt-field__label" :for="idControl">{{ etiqueta }}<span v-if="requerido" class="gt-field__required" aria-hidden="true">*</span></label>

      <select v-if="tipo === 'select'" class="form-select" :id="idControl" :name="nombre" :required="requerido" :disabled="deshabilitado"
              :autofocus="autofocus" :aria-describedby="describedby" :aria-invalid="invalido" v-bind="atributos">
        <option v-if="placeholder" value="" :selected="!valor" disabled>{{ placeholder }}</option>
        <option v-for="(op, i) in opciones" :key="i" :value="op.valor" :selected="igual(op.valor)">{{ op.etiqueta }}</option>
      </select>

      <textarea v-else-if="tipo === 'textarea'" class="form-control" :id="idControl" :name="nombre" :rows="rows" :required="requerido"
                :disabled="deshabilitado" :autofocus="autofocus" :maxlength="maxlength" :placeholder="placeholder" :aria-describedby="describedby"
                :aria-invalid="invalido" :value="texto" v-bind="atributos"></textarea>

      <div v-else-if="tipo === 'password' && mostrarOcultar" class="gt-field__group">
        <input class="form-control" :id="idControl" :name="nombre" type="password" :autocomplete="autocomplete" :inputmode="inputmode"
               :placeholder="placeholder" :maxlength="maxlength" :required="requerido" :disabled="deshabilitado" :autofocus="autofocus"
               :aria-describedby="describedby" :aria-invalid="invalido" v-bind="atributos">
        <button type="button" class="btn btn-outline-secondary" :data-toggle-password="idControl" :aria-controls="idControl" aria-pressed="false"
                aria-label="Mostrar contraseña"><span data-toggle-password-text>Mostrar</span></button>
      </div>

      <input v-else class="form-control" :id="idControl" :name="nombre" :type="tipo" :value="tipo === 'password' ? undefined : (valor === null ? undefined : valor)"
             :autocomplete="autocomplete" :inputmode="inputmode" :placeholder="placeholder" :maxlength="maxlength" :required="requerido"
             :disabled="deshabilitado" :autofocus="autofocus" :aria-describedby="describedby" :aria-invalid="invalido" v-bind="atributos">
    </template>

    <p v-if="ayuda" class="gt-field__help" :id="`${idControl}-ayuda`">{{ ayuda }}</p>
    <p v-if="error" class="gt-field__error" :id="`${idControl}-error`"><i class="fa-solid fa-circle-exclamation" aria-hidden="true"></i><span>{{ error }}</span></p>
  </div>
</template>
