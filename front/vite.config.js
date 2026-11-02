import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// Salida en app/static/dist, que Flask sirve como cualquier otro archivo estatico (CSP: script-src 'self').
// Cada pantalla es una entrada con nombre fijo (sesion.js, supervision.js...) que la plantilla enlaza como
// <script type="module">; Vue va en un fragmento compartido (chunks/), asi no se repite en cada pantalla.
export default defineConfig({
  plugins: [vue()],
  define: { __VUE_OPTIONS_API__: false, __VUE_PROD_DEVTOOLS__: false, __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false },
  build: {
    outDir: "../app/static/dist",
    emptyOutDir: true,
    sourcemap: false,
    rollupOptions: {
      input: { sesion: "src/sesion.js", supervision: "src/supervision.js", evaluacion: "src/evaluacion.js" },
      output: { entryFileNames: "[name].js", chunkFileNames: "chunks/[name]-[hash].js", assetFileNames: "[name][extname]" },
    },
  },
});
