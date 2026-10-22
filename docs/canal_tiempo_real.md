# Canal de tiempo real: qué manda el navegador y qué devuelve el servidor

La cámara la captura el **navegador** (`getUserMedia`); el servidor nunca abre un dispositivo. Cada cuadro viaja como JPEG
**binario** por Socket.IO (no base64) y vuelve, ya evaluado por el motor de visión, un objeto pequeño con las coordenadas y los
resultados (~1 KB). Código: `app/socket_events.py` (servidor) y `app/static/js/nucleo/transporte.js` (navegador).

## Reglas del canal

- **Solo con sesión iniciada.** Una conexión anónima se rechaza al conectar (`connect` lanza `ConnectionRefusedError`).
- **Mismo dominio.** Con `URL_PUBLICA` el canal acepta únicamente ese origen (más los de `ALLOWED_ORIGINS`); sin ella, el mismo origen.
- **Una conexión = un motor.** Los cuadros, el inicio y el cierre de una conexión se serializan con un candado propio: el motor no
  admite dos cuadros a la vez. Si se acumulan más de 4 cuadros pendientes, se descartan los excedentes (`error_frame`).
- **Tamaño y ritmo acotados.** Un mensaje que no son bytes, está vacío o pasa de 2 MiB (`SOCKET_MAX_BYTES`) se descarta, y cada
  conexión tiene un tope de cuadros por segundo (`LIMITE_CUADROS`, por defecto 60; el navegador manda ~20).
- **El servidor decide qué se mide.** Con `token` (firmado, con vencimiento) el tipo de ejercicio y el paciente salen de él; lo que
  diga el navegador se ignora.

## Eventos

### Navegador → servidor

| Evento | Datos | Qué hace |
|---|---|---|
| `iniciar_sesion` | `{token?, tipo_ejercicio?, usar_filtro?, modo_overlay?}` | Abre una sesión de ejercicio (un motor nuevo, el contador en 0). Con `token` valida que sea del usuario y no haya vencido; sin él, modo libre (no se guarda nada). Si ya había una sesión en la conexión, la guarda y la reemplaza. |
| `frame` | un JPEG (`Blob`/`bytes`) | Un cuadro de la cámara. Se reduce a 640 px de ancho, se evalúa y se responde con `frame_procesado`. |
| `toggle_filtro` | `{activo: bool}` | Enciende o apaga el suavizado OneEuro en vivo, sin reiniciar ni perder el contador. |
| `finalizar_sesion` | — (con *acuse*) | Guarda la sesión y responde por el acuse (ver abajo). El navegador espera hasta 2 s; si no llega, la desconexión la guarda igual. |

Valores de `tipo_ejercicio`: `squat`, `pushup`, `sit_to_stand`, `knee_extension` y `dibujar_articulaciones` (solo depuración).
`modo_overlay` (por defecto `true`): el servidor devuelve solo coordenadas y el navegador dibuja el esqueleto sobre su propio video.

### Servidor → navegador

| Evento | Datos | Cuándo |
|---|---|---|
| `sesion_lista` | `{tipo_ejercicio, usar_filtro, modo_overlay}` | Tras un `iniciar_sesion` válido: ya se pueden mandar cuadros. |
| `frame_procesado` | ver abajo | Por cada `frame`. |
| `error_sesion` | `{mensaje}` | No autenticado, token inválido o vencido, ejercicio inválido, o `frame` sin sesión abierta. |
| `error_frame` | `{mensaje}` | Un cuadro se descartó (inválido, exceso de ritmo o cola llena, o falló el motor con él). El navegador debe seguir. |

**Acuse de `finalizar_sesion`:** `{guardado: bool, repeticiones: int, mensaje: str, logro: str|null}`. `logro` es la frase de
felicitación comparada con la vez anterior (solo en las series de una cápsula).

### `frame_procesado`

Siempre: `count` (repeticiones), `detectado` (bool), `tiempo_backend_ms` (lo que tardó el servidor en este cuadro). En los
ejercicios con conteo, además:

| Campo | Significado |
|---|---|
| `estado_sesion` | `sin_persona`, `validando_postura`, `contando`, `persona_perdida` (máquina de estados del motor) |
| `mensaje` | texto del estado para el kinesiólogo |
| `multiples_personas` | hay más de una; se evalúa a la más cercana |
| `angulo_cadera`, `angulo_codo` o `angulo_rodilla` (+ `_izq`/`_der`) | ángulo principal del ejercicio, en grados |
| `direccion_sugerida` | `subir`, `bajar` o `null` (según la fase del movimiento) |
| `movimiento_brusco`, `velocidad_angular` | velocidad angular sobre el umbral / su valor (°/s) |
| `alerta_asimetria`, `asimetria_cadera`/`asimetria_codo` | diferencia entre lados sobre el umbral / su valor (no en `knee_extension`) |
| `rango_movimiento`, `repeticion_incompleta` | de la **última** repetición contada |
| `errores_forma`, `alerta_forma` | `[{nombre, valor, alerta, mensaje}]` (inclinación del tronco en sentadilla; alineación en flexiones) |
| `landmarks` | `[[x, y, visibilidad], …]` normalizados 0–1 (solo con `modo_overlay`) |
| `image` | JPEG anotado, solo si `modo_overlay` es falso |

## Flujo de una serie

```
navegador                                   servidor
   │── POST /mi/sesion/token ─────────────►│  firma {paciente, ejercicio, serie, objetivo, modo}
   │◄──────────────────────────── token ───│
   │── iniciar_sesion {token} ────────────►│  verifica; abre el motor
   │◄───────────────────────── sesion_lista│
   │── frame ─► (hasta 2–3 en vuelo) ─────►│  evalúa en serie
   │◄──────────────────── frame_procesado ─│  × cada cuadro
   │── finalizar_sesion ─────────────────►│  guarda el Registro (idempotente por sesión)
   │◄────────── acuse {guardado, logro…} ──│
```

Si la conexión se corta a mitad, la desconexión guarda lo realizado (`motivo_fin = desconexion`); guardar dos veces la misma sesión
nunca produce dos filas.

## Adaptación a la conexión (HU-28)

El navegador puede tener varios cuadros en vuelo y ajusta la calidad JPEG y el tamaño de la imagen según lo que mide
(`nucleo/adaptacion.js`); nunca baja los cuadros por segundo a propósito, porque el motor arma la sesión por número de cuadros.
Detalle y mediciones en `docs/medicion_caudal.md`.
