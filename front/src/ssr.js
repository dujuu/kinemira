/*
 * Dibujo de una pantalla en el servidor de pruebas (Node): la MISMA pantalla y el MISMO layout que en el navegador, pero a texto.
 * Solo lo usan las pruebas (tests/ssr.py) para comprobar lo que dibuja cada componente con los datos reales de cada ruta; la
 * aplicación en producción no lo carga ni necesita Node.
 */
import { createSSRApp, h } from "vue";
import { renderToString } from "vue/server-renderer";
import LayoutApp from "./layouts/LayoutApp.vue";
import LayoutPaciente from "./layouts/LayoutPaciente.vue";
import { fijarRutas } from "./lib/rutas.js";

const paginas = import.meta.glob("./paginas/*.vue", { eager: true });

export async function dibujar(datos) {
  fijarRutas(datos.global.rutas);
  const modulo = paginas[`./paginas/${datos.componente}.vue`];
  if (!modulo) throw new Error(`Falta el componente ${datos.componente}`);
  const Pagina = modulo.default;
  const raiz = createSSRApp({
    render: () => {
      const contenido = h(Pagina, datos.props);
      if (datos.layout === "paciente") return h(LayoutPaciente, { cabecera: Pagina.cabecera !== false }, { default: () => contenido });
      return h(LayoutApp, { sinBarra: datos.layout === "simple", sinAvisos: Pagina.sinAvisos === true }, { default: () => contenido });
    },
  });
  raiz.provide("pagina", datos.global);
  return renderToString(raiz);
}
