<!-- Pestaña «Programa» de la ficha: acceso de la persona mayor, guía por voz, cápsula vigente y asignaciones. -->
<script setup>
import { computed, inject } from "vue";
import CampoForm from "../CampoForm.vue";
import Chip from "../Chip.vue";
import FormularioPost from "../FormularioPost.vue";
import ModalConfirmar from "../ModalConfirmar.vue";
import ModalResultado from "../ModalResultado.vue";
import { fechaDia, fechaHora } from "../../lib/formato.js";
import { urlFor } from "../../lib/rutas.js";

const props = defineProps({
  programa: { type: Object, default: null },
  paciente: { type: Object, required: true },
  nombre: { type: String, required: true },
  objetivo_capsula_texto: { type: Object, default: () => ({}) },
  val_asignacion: { type: Object, default: () => ({}) },
  err_asignacion: { type: Object, default: () => ({}) },
  acceso_nuevo: { type: Object, default: null },
});
const idP = computed(() => props.paciente.id_paciente);
const acceso = computed(() => (props.programa ? props.programa.acceso : null));
const vozActiva = computed(() => props.paciente.guia_por_voz !== false);
const nombreCapsula = (a) => (a.Capsulas ? a.Capsulas.nombre : "Cápsula eliminada");
</script>

<template>
  <section aria-labelledby="titulo-pestana">
    <div class="gt-section-head">
      <h2 class="gt-section-head__title" id="titulo-pestana">Programa de entrenamiento</h2>
      <a class="btn btn-outline-secondary" :href="urlFor('capsulas.listar')">Mis cápsulas</a>
    </div>
    <template v-if="programa">
      <div class="gt-card mb-4" aria-labelledby="titulo-acceso">
        <h3 class="h5" id="titulo-acceso">Acceso de la persona mayor</h3>
        <p class="mb-2">
          <template v-if="acceso.estado === 'activo'">{{ nombre }} <strong>puede entrar</strong> con su código hasta el {{ fechaDia(acceso.expira_en, true) }}.
            <template v-if="acceso.ultimo_uso"> Último ingreso: {{ fechaHora(acceso.ultimo_uso) }}.</template><template v-else> Aún no ha entrado.</template></template>
          <template v-else-if="acceso.estado === 'caducado'">El código de {{ nombre }} <strong>caducó</strong> el {{ fechaDia(acceso.expira_en, true) }}. Genera uno nuevo.</template>
          <template v-else-if="acceso.estado === 'revocado'">El código anterior de {{ nombre }} <strong>se dejó sin efecto</strong>. Genera uno nuevo para que pueda entrar.</template>
          <template v-else>{{ nombre }} aún no tiene acceso. Genera un código para que pueda ver su cápsula y hacer su ejercicio desde su pantalla.</template>
        </p>
        <div class="gt-actions-row">
          <FormularioPost :action="urlFor('programa.generar_acceso', { id_paciente: idP })" class="d-inline">
            <button type="submit" class="btn btn-primary" data-loading-text="Generando...">{{ acceso.estado !== "sin_acceso" ? "Generar un código nuevo" : "Generar acceso" }}</button>
          </FormularioPost>
          <button v-if="acceso.estado === 'activo'" type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-revocar-acceso"
                  :data-confirm-action="urlFor('programa.revocar_acceso', { id_paciente: idP })">Dejar sin efecto</button>
        </div>
        <p class="gt-text-muted mt-2 mb-0">El código se muestra una sola vez. Un código nuevo deja sin efecto el anterior.</p>
      </div>

      <div class="gt-card mb-4" aria-labelledby="titulo-voz">
        <h3 class="h5" id="titulo-voz">Guía por voz</h3>
        <p class="mb-2">La pantalla de {{ nombre }} <strong>{{ vozActiva ? "habla" : "no habla" }}</strong> durante el ejercicio: dice el número de cada repetición, corrige la postura y la felicita. Todo lo que dice también aparece escrito.</p>
        <FormularioPost :action="urlFor('programa.voz', { id_paciente: idP })" class="d-inline">
          <input type="hidden" name="activa" :value="vozActiva ? '0' : '1'">
          <button type="submit" class="btn btn-outline-primary">{{ vozActiva ? "Desactivar la voz" : "Activar la voz" }}</button>
        </FormularioPost>
      </div>

      <p v-if="programa.advertencia" class="alert alert-warning" role="status">{{ programa.advertencia }}</p>
      <template v-if="programa.avisos_sensoriales && programa.avisos_sensoriales.length">
        <p v-for="(aviso, i) in programa.avisos_sensoriales" :key="i" class="alert alert-warning" role="status">{{ aviso }}</p>
      </template>

      <div class="gt-card mb-4" aria-labelledby="titulo-vigente">
        <h3 class="h5" id="titulo-vigente">Cápsula vigente</h3>
        <template v-if="programa.vigente">
          <p class="fs-5 mb-1"><strong>{{ nombreCapsula(programa.vigente) }}</strong>
            <span v-if="programa.vigente.Capsulas && programa.vigente.Capsulas.objetivo" class="gt-text-muted">· {{ objetivo_capsula_texto[programa.vigente.Capsulas.objetivo] || "" }}</span></p>
          <p class="mb-3">Del {{ fechaDia(programa.vigente.fecha_inicio, true) }} al {{ fechaDia(programa.vigente.fecha_termino, true) }} ·
            {{ programa.vigente.frecuencia_semanal }} {{ programa.vigente.frecuencia_semanal === 1 ? "vez" : "veces" }} por semana</p>
          <div class="gt-actions-row">
            <a class="btn btn-success" :href="urlFor('programa.supervisada', { id_paciente: idP })"><i class="fa-solid fa-play" aria-hidden="true"></i> Sesión supervisada</a>
            <button type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-finalizar-programa" data-confirm-title="¿Quitar la cápsula ahora?"
                    data-confirm-body="El paciente dejará de verla de inmediato, aunque esté en medio de una sesión. Sus resultados anteriores se conservan."
                    :data-confirm-action="urlFor('programa.finalizar', { id_paciente: idP, id_asignacion: programa.vigente.id })" data-confirm-label="Quitar cápsula">Quitar cápsula</button>
          </div>
        </template>
        <p v-else class="gt-text-muted mb-0">{{ nombre }} no tiene una cápsula vigente. Asigna una con el formulario de abajo.</p>
      </div>

      <div class="gt-card mb-4" id="asignar-capsula">
        <h3 class="gt-section-head__title mb-4">Asignar una cápsula</h3>
        <FormularioPost v-if="programa.capsulas.length" :action="urlFor('programa.asignar', { id_paciente: idP })">
          <p class="gt-form-legend">Los campos con * son obligatorios.</p>
          <CampoForm nombre="fkIdCapsula" etiqueta="Cápsula" tipo="select" :valor="val_asignacion.fkIdCapsula" :error="err_asignacion.fkIdCapsula" requerido
                     placeholder="Selecciona una cápsula" :opciones="programa.capsulas" />
          <div class="row g-3">
            <div class="col-12 col-md-4"><CampoForm nombre="fechaInicio" etiqueta="Inicio" tipo="date" :valor="val_asignacion.fechaInicio" :error="err_asignacion.fechaInicio" requerido /></div>
            <div class="col-12 col-md-4"><CampoForm nombre="fechaTermino" etiqueta="Término" tipo="date" :valor="val_asignacion.fechaTermino" :error="err_asignacion.fechaTermino" requerido /></div>
            <div class="col-12 col-md-4">
              <CampoForm nombre="frecuenciaSemanal" etiqueta="Veces por semana" tipo="number" :valor="val_asignacion.frecuenciaSemanal" :error="err_asignacion.frecuenciaSemanal" requerido
                         inputmode="numeric" :atributos="{ min: 1, max: 7, step: 1 }" ayuda="Otago propone 3, con un día de descanso entre sesiones." />
            </div>
          </div>
          <button type="submit" class="btn btn-primary" data-loading-text="Asignando...">Asignar cápsula</button>
        </FormularioPost>
        <p v-else class="gt-text-muted mb-0">Aún no tienes cápsulas para asignar. <a :href="urlFor('capsulas.nueva')">Crea la primera</a>.</p>
      </div>

      <template v-if="programa.otras.length">
        <h3 class="h5">Otras asignaciones</h3>
        <ul class="list-unstyled">
          <li v-for="a in programa.otras" :key="a.id" class="gt-card mb-2 d-flex flex-wrap justify-content-between align-items-center gap-2">
            <span><strong>{{ nombreCapsula(a) }}</strong>
              · {{ fechaDia(a.fecha_inicio) }} al {{ fechaDia(a.fecha_termino) }} · {{ a.frecuencia_semanal }}×/semana
              <Chip tipo="etiqueta" :texto="programa.estados[a.estado]" /></span>
            <button v-if="a.estado === 'futura'" type="button" class="btn btn-outline-danger" data-confirm-target="#confirmar-quitar-programa"
                    :data-confirm-action="urlFor('programa.quitar', { id_paciente: idP, id_asignacion: a.id })"
                    :aria-label="`Quitar la asignación de ${a.Capsulas ? a.Capsulas.nombre : 'la cápsula'}`">Quitar</button>
          </li>
        </ul>
      </template>
    </template>
  </section>

  <ModalConfirmar id="confirmar-revocar-acceso" titulo="¿Dejar sin efecto el código?" cuerpo="La persona ya no podrá entrar con él hasta que generes uno nuevo."
                  confirmar-etiqueta="Dejar sin efecto" confirmar-estilo="danger" />
  <ModalResultado v-if="acceso_nuevo" id="acceso-nuevo" :titulo="`Código de acceso de ${nombre}`" :valor="acceso_nuevo.codigo" valor-etiqueta="Código de acceso"
                  cerrar-etiqueta="Ya lo copié, cerrar">
    <p>Entrégaselo a {{ nombre }} (escrito o por mensaje). Esta es la única vez que podrás verlo.</p>
    <p class="mb-1">Con este enlace entra sin escribir nada:</p>
    <p><code class="user-select-all">{{ acceso_nuevo.enlace }}</code></p>
    <p class="gt-text-muted mb-0">Vale 180 días. No lo compartas con nadie más: da acceso a la cápsula de {{ nombre }}.</p>
  </ModalResultado>
  <ModalConfirmar id="confirmar-finalizar-programa" titulo="¿Quitar la cápsula ahora?" cuerpo="El paciente dejará de verla de inmediato. Sus resultados anteriores se conservan." confirmar-etiqueta="Quitar cápsula" confirmar-estilo="danger" />
  <ModalConfirmar id="confirmar-quitar-programa" titulo="¿Quitar la asignación?" cuerpo="Aún no empieza: no hay datos que perder." confirmar-etiqueta="Quitar" confirmar-estilo="danger" />
</template>
