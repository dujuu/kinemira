# Trabajo futuro — Adult-Trainer (visión computacional)

Alcance no implementado en esta etapa, con la justificación de por qué queda
fuera y qué se necesitaría para abordarlo. Pensado para la sección de
"trabajo futuro" del informe final.

## 1. Validación de L2/L3 con repeticiones defectuosas
**Estado actual:** L2 (calidad de repetición: rango de movimiento, velocidad
angular) y L3 (asimetría izquierda/derecha) están implementados y sus
umbrales heurísticos documentados en el código, pero **nunca se probaron
contra una repetición real mal ejecutada** — los únicos videos disponibles
(`squat2.mp4`, `push1.mp4`) muestran ejecución correcta.

**Qué falta:** grabar un video corto con repeticiones deliberadamente
incompletas, asimétricas o bruscas, y confirmar que las alertas
(`repeticion_incompleta`, `movimiento_brusco`, `alerta_asimetria`) disparan
cuando corresponde, ajustando los umbrales si hace falta.

**Por qué queda para más adelante:** requiere grabación nueva (con Juan u
otro voluntario), que se decidió agrupar junto con el resto de las pruebas
en vivo y quedó fuera del alcance de esta entrega.

## 2. Aporte B — Equilibrio / riesgo de caída (sway)
**Diseño ya pensado (no implementado):** medir el balanceo postural durante
una prueba estática (análoga a la prueba de Romberg clínica: ~30 s en
bipedestación), usando el punto medio de las caderas como proxy del centro
de masa y normalizando las métricas por el ancho de hombros de la persona
(para que sean comparables entre encuadres/distancias a la cámara). Métricas
propuestas, análogas a las de posturografía con plataforma de fuerza:
longitud de la trayectoria del centro de masa, dispersión RMS, área de la
elipse de balanceo (95 %) y velocidad media.

**Por qué NO se implementó y por qué NO se define un umbral de riesgo:**
- **No hay datos temporales para calibrar.** El sway se mide sobre una serie
  temporal (el recorrido del centro de masa en el tiempo); un dataset de
  imágenes estáticas no serviría, y no hay ningún video de prueba de
  equilibrio en el repo — a diferencia de L1-L3, acá no había ni siquiera
  un caso (n=1) para verificar que el cálculo es razonable sobre una persona
  real.
- **Los datasets públicos de riesgo de caída no son reutilizables
  directamente.** Datasets como SisFall o UP-FALL fueron capturados con su
  propia cámara y procesados con su propio pipeline de detección; sus
  umbrales de riesgo publicados no son transferibles a esta implementación
  (distinta cámara, distinto modelo de pose — BlazePose vía MediaPipe—,
  distinto filtro de suavizado, distinta normalización). Para ser
  comparables habría que conseguir el **video crudo** de esos estudios y
  reprocesarlo con este mismo pipeline, y la mayoría no distribuye el video
  crudo por privacidad de los pacientes.
- **Un umbral de "riesgo de caída" con n=1 (o unas pocas personas sanas) no
  tiene validez clínica.** Definir qué sway es "normal" vs. "de riesgo"
  requiere una muestra con variabilidad real (edades, con y sin historial de
  caídas) y, idealmente, contraste contra un gold standard (plataforma de
  fuerza). Publicar un número inventado sería irresponsable en un tema de
  seguridad de adultos mayores.

**Qué se necesitaría para completarlo:** grabar un pequeño conjunto de
videos (Juan y otros voluntarios) parados quietos ~30 s, reprocesarlos con
este pipeline para obtener una distribución real de sway "normal" bajo esta
medición específica (no un umbral clínico validado, pero sí una referencia
mejor que n=1). Se decidió postergar esta recolección de datos al próximo
curso.

## Resumen de decisiones (2026-07-10)
Se prioriza cerrar esta etapa con **L1-L6 (implementados y verificados) +
Aporte A: detección de errores de forma (implementado y calibrado con los
videos existentes del repo)**. La validación de L2/L3 con reps defectuosas y
el Aporte B completo (equilibrio) quedan documentados aquí como propuesta de
trabajo futuro, con la arquitectura ya diseñada para no partir de cero.

## Criterio de conteo de flexiones (extensión completa) y su referencia
`push1.mp4` no tiene «4 repeticiones reales»: es un compilado de variantes con más de
14 flexiones (ver `docs/ablacion/push1_hoja_de_contacto.jpg`). El motor solo cuenta las
de recorrido completo (codo ≤ 90° y de vuelta a ≥ 150°); el resultado depende del
entorno (4, 6 o 7) porque varias flexiones bajan cerca de los 90°. No hay falsos
positivos, pero sí repeticiones válidas sin contar cuando la persona no extiende del todo.

Falta: (1) decidir con el cliente si se exige extensión completa; (2) un video propio,
grabado a una persona, con el conteo hecho a mano por dos personas antes de calibrar;
(3) si se afloja la regla, evaluar umbrales de histéresis sobre ese video. Referencia
útil para el diseño: contar por prominencia de picos/valles de la señal (la lógica de
`scipy.signal.find_peaks`) en lugar de umbrales fijos.
