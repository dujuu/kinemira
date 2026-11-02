<!-- Pestaña «Rutinas» de la ficha: las rutinas del paciente y el formulario para crear una. -->
<script setup>
import EstadoVacio from "../EstadoVacio.vue";
import FormularioRutina from "../FormularioRutina.vue";
import ModalConfirmar from "../ModalConfirmar.vue";
import { urlFor } from "../../lib/rutas.js";

defineProps({
  rutinas: { type: Array, default: () => [] },
  ejercicios_por_rutina: { type: Object, default: () => ({}) },
  objetivo_texto: { type: Object, default: () => ({}) },
  id_paciente: { type: Number, required: true },
  val_rutina: { type: Object, default: () => ({}) },
  err_rutina: { type: Object, default: () => ({}) },
  objetivos_rutina: { type: Array, default: () => [] },
});
// Igual que el filtro `truncate(120)` de Jinja: corta en la última palabra entera y agrega «...» (no toca textos de hasta 125 caracteres).
function truncar(t, n) {
  if (t.length <= n + 5) return t;
  const corte = t.slice(0, n - 3);
  const i = corte.lastIndexOf(" ");
  return `${i >= 0 ? corte.slice(0, i) : corte}...`;
}
</script>

<template>
  <section aria-labelledby="titulo-pestana">
    <div class="gt-section-head">
      <h2 class="gt-section-head__title" id="titulo-pestana">Rutinas</h2>
      <a class="btn btn-primary" href="#crear-rutina"><i class="fa-solid fa-plus" aria-hidden="true"></i> Crear rutina</a>
    </div>
    <div v-if="rutinas.length" class="gt-cards-grid">
      <article v-for="r in rutinas" :key="r.id" class="gt-card">
        <h3 class="gt-cards-grid__title">{{ r.titulo }}</h3>
        <p class="gt-cards-grid__meta">{{ objetivo_texto[r.objetivo] || r.objetivo || "Sin objetivo" }}<template v-if="r.duracion"> · {{ r.duracion }} minutos</template></p>
        <p v-if="r.notas">{{ truncar(r.notas, 120) }}</p>
        <div class="gt-actions-row">
          <a class="btn btn-outline-secondary" :href="urlFor('rutinas.editar', { id_rutina: r.id })" :aria-label="`Editar los datos de ${r.titulo}`">Editar</a>
          <a class="btn btn-outline-secondary" :href="urlFor('rutinas.seleccionar_ejercicio', { id_rutina: r.id })"
             :aria-label="`Ejercicios de ${r.titulo} (${ejercicios_por_rutina[r.id] || 0})`">Ejercicios ({{ ejercicios_por_rutina[r.id] || 0 }})</a>
          <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-eliminar-rutina" :data-confirm-title="`¿Eliminar la rutina ${r.titulo}?`"
                  data-confirm-body="Esta acción no se puede deshacer." :data-confirm-action="urlFor('rutinas.eliminar', { id_rutina: r.id })"
                  data-confirm-label="Eliminar rutina" :aria-label="`Eliminar rutina ${r.titulo}`">Eliminar</button>
        </div>
      </article>
    </div>
    <EstadoVacio v-else icono="fa-solid fa-dumbbell" titulo="Este paciente aún no tiene rutinas" texto="Crea una rutina y agrégale ejercicios del catálogo."
                 :accion="{ etiqueta: 'Crear rutina', url: '#crear-rutina' }" :nivel="3" />

    <div class="gt-card mt-4" id="crear-rutina">
      <h3 class="gt-section-head__title mb-4">Crear rutina</h3>
      <FormularioRutina :accion="urlFor('rutinas.nueva', { id_paciente })" enviar="Crear rutina" carga="Creando..." :valores="val_rutina" :errores="err_rutina" :objetivos_rutina="objetivos_rutina" />
    </div>
  </section>
  <ModalConfirmar id="confirmar-eliminar-rutina" titulo="¿Eliminar la rutina?" cuerpo="Esta acción no se puede deshacer." confirmar-etiqueta="Eliminar rutina" confirmar-estilo="danger" />
</template>
