/*
 * Arranque de las pantallas hechas con Vue (todas salvo las tres con cámara, que traen su propia entrada).
 *
 * El servidor entrega un bloque <script type="application/json" id="datos-pagina"> con el nombre del componente, sus datos y lo
 * global (usuario, navegación, marca, avisos, token CSRF y mapa de rutas); aquí se carga el componente de src/paginas/ (un archivo
 * por pantalla, descargado solo cuando se necesita) y se monta dentro de su layout.
 */
import { createApp, h, reactive } from "vue";
import LayoutApp from "./layouts/LayoutApp.vue";
import LayoutPaciente from "./layouts/LayoutPaciente.vue";
import { fijarRutas } from "./lib/rutas.js";

const datos = JSON.parse(document.getElementById("datos-pagina").textContent);
fijarRutas(datos.global.rutas);

const paginas = import.meta.glob("./paginas/*.vue");

async function arrancar() {
  const cargar = paginas[`./paginas/${datos.componente}.vue`];
  if (!cargar) throw new Error(`Falta el componente ${datos.componente}`);
  const Pagina = (await cargar()).default;
  const raiz = createApp({
    render: () => {
      const contenido = h(Pagina, datos.props);
      if (datos.layout === "paciente") return h(LayoutPaciente, { cabecera: Pagina.cabecera !== false }, { default: () => contenido });
      return h(LayoutApp, { sinBarra: datos.layout === "simple", sinAvisos: Pagina.sinAvisos === true }, { default: () => contenido });
    },
  });
  raiz.provide("pagina", reactive(datos.global));       // reactivo: una pantalla que se actualiza sin recargar puede cambiar los avisos
  raiz.mount("#app");
  if (window.GtUi) window.GtUi.init();      // modales, autodescarte de avisos y foco del primer error sobre lo que Vue acaba de dibujar
}

arrancar();
