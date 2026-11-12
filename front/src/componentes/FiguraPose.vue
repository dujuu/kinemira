<!--
  Figura de seguimiento: un esqueleto de huesos y articulaciones que marcha en el lugar dentro de un visor con esquinas,
  como lo que el motor de visión «ve». Es decorativa (aria-hidden) y vive en el escenario del inicio y del inicio de sesión.
  Los huesos son líneas encadenadas (muslo > pantorrilla, brazo > antebrazo) que giran alrededor de su articulación; todo el
  movimiento está en diseno.css y solo corre si la persona no pidió reducir el movimiento (si no, la figura queda en pose).
-->
<template>
  <figure class="gt-fig" aria-hidden="true">
    <svg class="gt-fig__svg" viewBox="0 0 320 440" focusable="false">
      <!-- visor: cuatro esquinas -->
      <path class="gt-fig__visor" d="M18 58V18h40M262 18h40v40M302 382v40h-40M58 422H18v-40" pathLength="1" />
      <!-- suelo con marcas -->
      <path class="gt-fig__suelo" d="M30 402h260" pathLength="1" />
      <path class="gt-fig__marcas" d="M50 402v8M90 402v8M130 402v8M170 402v8M210 402v8M250 402v8" />
      <!-- eje vertical de referencia desde la cadera y arco del ángulo -->
      <path class="gt-fig__eje" d="M160 232v78" />
      <path class="gt-fig__arco" d="M160 276A44 44 0 0 0 204 232" pathLength="100" />

      <!-- piernas: la de atrás (lejana) y la de adelante -->
      <g class="gt-fig__muslo gt-fig__muslo--b gt-fig__lejos">
        <path class="gt-fig__hueso" d="M160 232v84" pathLength="1" />
        <g class="gt-fig__pantorrilla gt-fig__pantorrilla--b">
          <path class="gt-fig__hueso" d="M160 316v82l28 0" pathLength="1" />
          <circle class="gt-fig__art" cx="160" cy="398" r="6" />
        </g>
        <circle class="gt-fig__art" cx="160" cy="316" r="6.5" />
      </g>

      <!-- brazo de atrás -->
      <g class="gt-fig__brazo gt-fig__brazo--b gt-fig__lejos">
        <path class="gt-fig__hueso" d="M160 108v64" pathLength="1" />
        <g class="gt-fig__antebrazo gt-fig__antebrazo--b">
          <path class="gt-fig__hueso" d="M160 172v60" pathLength="1" />
          <circle class="gt-fig__art" cx="160" cy="232" r="5.5" />
        </g>
        <circle class="gt-fig__art" cx="160" cy="172" r="6" />
      </g>

      <!-- tronco y cabeza -->
      <path class="gt-fig__hueso" d="M160 90v142" pathLength="1" />
      <circle class="gt-fig__cabeza" cx="160" cy="62" r="22" />

      <!-- pierna de adelante -->
      <g class="gt-fig__muslo gt-fig__muslo--a">
        <path class="gt-fig__hueso" d="M160 232v84" pathLength="1" />
        <g class="gt-fig__pantorrilla gt-fig__pantorrilla--a">
          <path class="gt-fig__hueso" d="M160 316v82l28 0" pathLength="1" />
          <circle class="gt-fig__art" cx="160" cy="398" r="6" />
        </g>
        <circle class="gt-fig__art" cx="160" cy="316" r="7.5" />
      </g>

      <!-- brazo de adelante -->
      <g class="gt-fig__brazo gt-fig__brazo--a">
        <path class="gt-fig__hueso" d="M160 108v64" pathLength="1" />
        <g class="gt-fig__antebrazo gt-fig__antebrazo--a">
          <path class="gt-fig__hueso" d="M160 172v60" pathLength="1" />
          <circle class="gt-fig__art" cx="160" cy="232" r="6" />
        </g>
        <circle class="gt-fig__art" cx="160" cy="172" r="6.5" />
      </g>

      <circle class="gt-fig__art" cx="160" cy="108" r="7" />
      <circle class="gt-fig__art gt-fig__art--cadera" cx="160" cy="232" r="8" />

      <!-- línea de barrido -->
      <rect class="gt-fig__barrido" x="18" y="18" width="284" height="2" />
    </svg>
    <figcaption class="gt-fig__lectura">
      <span class="gt-fig__estado"><span class="gt-fig__punto"></span>Seguimiento activo</span>
      <span class="gt-fig__medida"><span class="gt-fig__nombre">Cadera</span><span class="gt-fig__angulo"></span></span>
    </figcaption>
  </figure>
</template>
