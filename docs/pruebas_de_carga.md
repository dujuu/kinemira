# Pruebas de carga — línea base del diseño actual (Fase 1)

Herramientas: `scripts/carga/sembrar.py` (crea y borra K kinesiólogos × N pacientes con prefijo `carga-`), `scripts/carga/generar.py`
(pacientes con cámara simulada + kinesiólogos navegando) y `scripts/carga/escalones.py` (levanta el servidor como el contenedor, corre un
escalón y lo apaga). Solo contra la base y el servidor locales; se niegan a correr contra otra cosa.

## Qué hace cada paciente simulado
Abre su enlace, entra, pide el token de la serie, abre el WebSocket con su cookie de zona, manda cuadros JPEG de `squat2.mp4` (640×480, ≈34 KB)
como el navegador (hasta 20 por segundo, 2 en vuelo, esperando respuesta) durante 30 s, y cierra con `finalizar_sesion` (el guardado). Cada
kinesiólogo inicia sesión y recorre inicio, panel, pacientes, cápsulas y una ficha, en bucle, durante toda la prueba.

## Resultados (servidor = gunicorn, 1 worker, 50 hilos, igual que el `Dockerfile`)

| Pacientes simultáneos | Completaron y guardaron | fps por paciente (mediana) | Cuadro en el servidor p50 / p95 | RAM del servidor | Observación |
|---|---|---|---|---|---|
| 5 (1×5) | 5 / 5 | 16,9 | 55 / 77 ms | — | Funciona bien |
| 10 (1×10) | 10 / 10 | 9,5 | 99 / 172 ms | 1,2 GB | Ya bajo 15 fps |
| 20 (2×10) | 20 / 20 | 4,3 | 191 / 360 ms | 2,1 GB | Todos bajo 8 fps |
| 50 (5×10) | 50 / 50 | 2,5 | 284 / 630 ms | 3,9 GB | Guardar series: p95 2,8 s |
| 100 (10×10) | 75 / 100 | 2,0 | 251 / 820 ms | 5,0 GB | 25 no lograron conectar la cámara; entrar al sistema: p50 6,7 s |
| 200 (10×20) | 70 / 200 | 2,3 | 209 / 642 ms | 4,2 GB | 130 no completaron; entrar: p50 8 s; panel del kine: p95 15 s |
| 100, con 200 hilos (diagnóstico) | 100 / 100 | 0,8 | 215 / 1 222 ms | 7,1 GB | Conectan todos, pero más lento aún |

Referencia de un solo paciente: 20 fps y 30 ms por cuadro en el servidor (coincide con `docs/medicion_caudal.md`).
El escalón de 500 no se corrió: la memoria libre del equipo (≈11 GB) no alcanzaba y el generador tiene un freno que apaga el servidor si
quedan menos de 2,5 GB.

## Lo que se puede afirmar
1. **El rendimiento total del servidor es casi fijo**: sumando los fps de todos los pacientes dan ≈85 a 150 cuadros por segundo en cualquier
   escalón. Más pacientes solo reparten esa cantidad: con 5 llega a cada uno 17 fps; con 50, 2,5.
2. **El proceso no pasó de ≈450 % de CPU** (4,5 núcleos) en ningún escalón, aunque el equipo tiene 8: el motor corre en un solo proceso de Python.
3. **La memoria crece con cada sesión de cámara**: ≈70 a 80 MB por paciente (1,2 GB con 10; 3,9 GB con 50; 7,1 GB con 100).
4. **Cuando hay muchos pacientes con cámara, se degrada el resto del sistema**, no solo la cámara: entrar al sistema tardó 6 a 8 s y el panel
   del kinesiólogo 4 a 15 s, y hubo conexiones cortadas (`Connection reset`).
5. **El tope de 50 hilos explica que no conecten**: con 200 hilos conectaron los 100 (diagnóstico). No mejora la calidad: empeora.
6. **Integridad: sin pérdida ni mezcla.** Las 230 series que el servidor confirmó guardadas están las 230 en la base; las 15 cortadas
   quedaron como `desconexion`, como está diseñado. Cero fugas de datos entre kinesiólogos en todas las pantallas revisadas.

## Lo que NO se puede afirmar (límites de esta medición)
- **Equipo sobrecargado**: generador, servidor y Postgres corrieron en las mismas 8 CPU (carga del sistema 12 a 28). Los números absolutos
  son peores de lo que daría un servidor aparte; la forma (rendimiento total fijo, memoria por sesión) debería mantenerse. No se verificó en
  un servidor separado.
- **Cámara simulada**: son los mismos 120 cuadros en bucle, sin navegador ni red doméstica. No se midió si el conteo de repeticiones sigue
  siendo correcto con pocos fps.
- **El umbral «bajo 8 fps = inutilizable» es un criterio mío**, sin validar. `docs/medicion_caudal.md` dice que el conteo depende de la
  cantidad de cuadros; falta medir a qué fps deja de contar bien.
- No se probó con varios workers, ni con la visión fuera del servidor, ni Postgres con réplicas: eso es la Fase 2.
- No se midió el límite de ingreso por IP (se subió para poder generar la carga).

## Conclusión para la Fase 2
Con el diseño actual, **un servidor atiende cómodamente ≈5 pacientes con cámara a la vez** (≥15 fps) y ≈10 con calidad ya reducida. Para
cientos o miles hace falta sacar la visión del servidor (al navegador del paciente) o repartirla en varios procesos, y sacar el estado de la
serie de la memoria del proceso. La elección es una decisión de arquitectura pendiente.
