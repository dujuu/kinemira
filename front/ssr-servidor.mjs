// Proceso de larga vida para las pruebas: lee una línea JSON por pantalla ({id, datos}) y responde otra ({id, html} o {id, error}).
// Así pytest no arranca Node en cada petición. Lo inicia tests/ssr.py; requiere `npm run build:ssr`.
import { createInterface } from "node:readline";
import { dibujar } from "./dist-ssr/ssr.js";

const lector = createInterface({ input: process.stdin });
for await (const linea of lector) {
  const { id, datos } = JSON.parse(linea);
  try {
    process.stdout.write(JSON.stringify({ id, html: await dibujar(datos) }) + "\n");
  } catch (e) {
    process.stdout.write(JSON.stringify({ id, error: String((e && e.stack) || e) }) + "\n");
  }
}
