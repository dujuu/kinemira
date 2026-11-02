import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// Compilación para Node (solo pruebas): `npm run build:ssr` deja front/dist-ssr/ssr.js, que usa ssr-servidor.mjs.
export default defineConfig({
  plugins: [vue()],
  build: { ssr: "src/ssr.js", outDir: "dist-ssr", emptyOutDir: true, rollupOptions: { output: { entryFileNames: "ssr.js", format: "es" } } },
});
