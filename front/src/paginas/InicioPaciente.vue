<!-- Inicio de la persona mayor: su cápsula de hoy y en cuál va (reemplaza a views/paciente/inicio.html; HU-13). -->
<script setup>
import { computed, inject } from "vue";
import { urlFor } from "../lib/rutas.js";

const props = defineProps({ nombre: { type: String, default: "" }, plan: { type: Object, default: null }, acompanante: { type: Boolean, default: false } });
const pagina = inject("pagina");
const hayPasos = computed(() => Boolean(props.plan && props.plan.pasos && props.plan.pasos.length));
const terminada = computed(() => hayPasos.value && props.plan.resumen.terminada);
const puedeSeguir = computed(() => hayPasos.value && !props.plan.resumen.terminada);
const plural = (n) => (n === 1 ? "ejercicio" : "ejercicios");
</script>

<template>
  <p v-if="acompanante" class="px-mensaje px-mensaje--aviso" role="status">Estas sesiones se hacen con alguien que acompañe. Quien acompaña puede guiar con las manos mientras el sistema registra.</p>
  <!-- Sin cápsula vigente: lo dice claro y no deja ninguna acción que no lleve a ninguna parte. -->
  <section v-if="plan === null" class="px-bienvenida">
    <span class="px-insignia px-insignia--aviso" aria-hidden="true"><i class="fa-solid fa-mug-hot"></i></span>
    <p class="px-sobretitulo">Hola, {{ nombre }}</p>
    <h1 class="px-titulo">Hoy no tienes ejercicios</h1>
    <p class="px-grande">Todavía no tienes una cápsula de ejercicios. Pídele una a tu kinesiólogo.</p>
  </section>
  <section v-else-if="!hayPasos" class="px-bienvenida">
    <span class="px-insignia px-insignia--aviso" aria-hidden="true"><i class="fa-solid fa-mug-hot"></i></span>
    <p class="px-sobretitulo">Hola, {{ nombre }}</p>
    <h1 class="px-titulo">Hoy no tienes ejercicios</h1>
    <p class="px-grande">Tu cápsula todavía no tiene ejercicios. Avísale a tu kinesiólogo.</p>
  </section>
  <section v-else-if="terminada" class="px-bienvenida">
    <span class="px-insignia px-insignia--exito" aria-hidden="true"><i class="fa-solid fa-circle-check"></i></span>
    <p class="px-sobretitulo">Hola, {{ nombre }}</p>
    <h1 class="px-titulo">¡Muy bien, terminaste por hoy!</h1>
    <p class="px-grande">Hiciste los {{ plan.resumen.total }} {{ plural(plan.resumen.total) }} de tu cápsula.</p>
    <p class="px-grande"><a :href="urlFor('mi.resumen')">Ver cómo me fue</a></p>
  </section>
  <template v-else>
    <div>
      <p class="px-sobretitulo">Hola, {{ nombre }}</p>
      <!-- El dato importante, en el tamaño mayor: cuánto falta, como «ejercicio N de M» (sin barras finas ni porcentajes). -->
      <h1 class="px-titulo">Ejercicio {{ plan.resumen.actual_numero }} de {{ plan.resumen.total }}</h1>
      <p class="px-grande px-suave">Tu cápsula: {{ plan.capsula.nombre }}</p>
    </div>
    <ol class="px-lista" aria-label="Tus ejercicios de hoy">
      <li v-for="(p, i) in plan.pasos" :key="i" :class="['px-paso', { 'px-paso--actual': p.estado === 'actual', 'px-paso--hecho': p.estado === 'hecho' }]"
          :aria-current="p.estado === 'actual' ? 'step' : undefined">
        <span class="px-paso__marca" aria-hidden="true"><i v-if="p.estado === 'hecho'" class="fa-solid fa-check"></i><template v-else>{{ i + 1 }}</template></span>
        <span class="px-paso__texto">{{ p.nombre }}<span class="px-visualmente-oculto">{{ p.estado === "hecho" ? ", ya lo hiciste" : p.estado === "actual" ? ", te toca ahora" : "" }}</span>
          <span class="px-paso__dosis">{{ p.dosis_texto }}</span></span>
      </li>
    </ol>
  </template>

  <div class="px-acciones">
    <a v-if="puedeSeguir" class="px-boton" :href="urlFor('mi.sesion')"><i class="fa-solid fa-play" aria-hidden="true"></i>{{ plan.resumen.completados ? "Seguir" : "Empezar" }}</a>
    <form method="post" :action="urlFor('mi.salir')">
      <input type="hidden" name="csrf_token" :value="pagina.csrf">
      <button type="submit" class="px-boton px-boton--secundario">Salir</button>
    </form>
  </div>
</template>
