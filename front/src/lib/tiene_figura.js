// ¿Hay una figura de demostración para este ejercicio? Usa los mismos datos que FiguraEjercicio.vue (uno por `tipo_evaluacion`).
import datos from "./figuras.json";

export const tieneFigura = (tipo) => Boolean(tipo && datos[tipo]);
