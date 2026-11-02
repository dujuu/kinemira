# Kinemira — Informe final de Proyecto 4

*Sistema de apoyo al ejercicio en casa de personas mayores, con evaluación por cámara y seguimiento del kinesiólogo.*
*Cliente: Hogar de Cristo, Programa Más Adultos Mayores Autovalentes. Universidad de Tarapacá, 2026.*

> **Estado del documento (2 de noviembre de 2026): borrador con todo lo que el código y su documentación permiten afirmar.** Donde falta un
> resultado que solo puede dar una persona (una prueba con adultos mayores, una firma, una medición en una casa) está marcado
> `[PENDIENTE]` y **no se completó con supuestos**. Las cifras salen de los documentos de `docs/` y de la corrida de pruebas del 2/11/2026;
> cada una dice de dónde.

---

## 1. Resumen

Kinemira permite que el kinesiólogo arme **cápsulas** de ejercicios (a partir de la biblioteca del Programa de Ejercicios de Otago), se las
asigne a una persona mayor y vea cómo le va; y que la persona mayor las haga **en su casa**, sola, con una pantalla pensada para ella que la
guía por voz y por texto, cuenta sus repeticiones con la cámara del navegador y le da refuerzo positivo. El kinesiólogo ve la evolución, la
adherencia, deja observaciones, ajusta el plan sin perder el historial y descarga un reporte en PDF.

El proyecto parte de un sistema heredado de 2023 (encargado en su momento por SENAMA) y de un motor de visión por computador mejorado en el
ramo anterior. En las 17 semanas de Proyecto 4 (17/08 al 14/12/2026) se construyó el sistema completo alrededor de ese motor, **sin modificarlo**.

**Lo que se entrega:** de las 44 historias del backlog (174 puntos), 43 tienen su entregable (código con pruebas; en HU-34 y HU-35, documentos y
herramientas) y 1 se descartó (segundo factor, §7). De esas 43, **cuatro quedan solo parcialmente cerradas porque les falta algo externo al código**:
HU-31 (dominio, servidor y certificado reales), HU-33 (grabar las repeticiones mal hechas), HU-28 (medición en domicilios reales y el conteo en
conexiones lentas) y HU-34 (las pruebas con personas mayores, que **no se han hecho**; §4 y §5).

## 2. Contexto y problema

La persona mayor del Programa debe hacer sus ejercicios de prevención de caídas varias veces por semana, pero el kinesiólogo no puede estar con
cada una. El sistema de 2023 medía ejercicios con cámara en el box, pero no guardaba los resultados, no tenía cuentas seguras ni forma de que la
persona lo usara sola. El mandato del cliente (documento base) pide **cápsulas de entrenamiento, refuerzo positivo y un plan de mejora**.

| Brecha del sistema heredado | Qué se hizo |
|---|---|
| Las evaluaciones se perdían al cerrar la pantalla | Se guardan por serie y por tipo de medición (HU-04); historial en la ficha (HU-05) |
| Contraseñas en texto plano | scrypt, migración de las heredadas y restricción en la base (HU-29) |
| Rutinas vacías, sin ejercicios | Rutinas con ejercicios ordenados (HU-01, HU-02) y cápsulas (HU-08 a HU-10) |
| Biblioteca desconectada de la cámara | La cámara evalúa el ejercicio real de la rutina (HU-03); alta y búsqueda de ejercicios (HU-07, HU-37) |
| Ayuda de voz comprometida y no implementada | Guía por voz con la API del navegador, también escrita (HU-18 a HU-22) |
| Sin acceso para la persona mayor | Acceso por código personal y recorrido que avanza solo (HU-12 a HU-17) |

## 3. Qué se construyó

### 3.1 Por sprint

Cada sprint dejó un incremento en el repositorio, con integración continua en verde (CI en los PR #1 a #4; el PR del Sprint 6 está por abrir).

| Sprint | Historias | Resultado |
|---|---|---|
| 1 | HU-01, HU-03, HU-04, HT-03, HT-04, HT-05, HT-27 | Ejercicios en rutinas, evaluación con cámara que guarda resultados, separación en capas, CI, pruebas del motor y medición del caudal |
| 2 | HU-02, HU-05, HU-06, HU-07, HU-08, HU-09, HU-10, HU-37, HT-06 | Biblioteca de Otago, cápsulas privadas, asignaciones con vigencia, historial, limitaciones y modelo de datos al día |
| 3 | HU-12 a HU-17, HT-07 | La persona mayor como usuaria: acceso por código, recorrido que avanza solo, sesión supervisada y accesibilidad verificada con axe-core |
| 4 | HU-18 a HU-22, HU-29, HU-30, HT-09 | Guía por voz, corrección en lenguaje corriente, refuerzo positivo, resumen; contraseñas derivadas, acceso por fila y canal de cámara endurecido |
| 5 | HU-11, HU-23, HU-25, HU-28, HU-31, HU-33, HT-08 | Evolución y observaciones, ajuste del plan, advertencia de ejercicio no apto, conexión del domicilio, publicación con certificado, validación de alertas y documentación técnica |
| 6 | HU-24, HU-26, HU-32, HU-34, HU-35 | Adherencia, reporte en PDF, cuentas, manuales y protocolo de pruebas con usuarios; rediseño de las pantallas de la persona mayor |

El detalle de cada cambio, con cómo se verificó, está en `docs/registro_cambios.md`.

### 3.2 Arquitectura

- **El navegador captura la cámara y el servidor solo evalúa:** cuadros JPEG binarios por Socket.IO, el servidor responde coordenadas. El servidor puede
  correr en un contenedor sin hardware y la cámara es la de cada casa. Exige HTTPS fuera de `localhost`.
- **Capas:** ruta → formulario (WTForms) → servicio puro (sin Flask ni base) → repositorio → Postgres (Supabase). Las reglas (progreso, evolución,
  adherencia, recorrido) se prueban sin servidor.
- **Seguridad en la base y no solo en las rutas:** políticas de fila (RLS) por rol; cada petición consulta con un JWT de 2 minutos que lleva la identidad de quien la hace.
- **El motor de visión no se modifica** (`app/functions.py`): sus umbrales están calibrados contra una versión concreta de MediaPipe y de su modelo, y hay
  pruebas que reproducen el conteo sobre videos reales. Todo lo demás se construyó alrededor.
- **Pantalla de la persona mayor aparte de la del profesional:** otro layout y otros estilos, contraste 7:1, texto de 24 px, objetivos de 72 px y como máximo
  dos acciones por pantalla.

Las 11 decisiones de arquitectura, con su porqué y su costo, están en `docs/decisiones_arquitectura.md`. El esquema real tiene 20 migraciones.

## 4. Resultados verificables

### 4.1 Pruebas automáticas (corrida del 2/11/2026)

| Conjunto | Resultado |
|---|---|
| Aplicación (con Postgres local y las 20 migraciones: reglas, rutas, RLS con JWT firmados, la app real bajo RLS) | **1250 pasan**, 1 omitida, 4 `xfail` (defectos conocidos del motor, documentados) |
| JavaScript sin navegador (`node --test`) | **97 pasan**, 0 fallan |
| Motor de visión sobre videos reales (`pytest -m vision`) | **15 pasan** |
| Estilo (`ruff`) | sin observaciones |
| Navegador real (Chrome, `E2E=1`) | 16 pruebas definidas; **no se repitieron en esta corrida** (las 4 del paciente con axe pasaron el 28/10) |

Una observación honesta: al repetir el conteo final aparecieron tres pruebas que fallaban solo entre las 00:00 y la 01:00 (hora de Chile) porque fechaban
la actividad como «ahora − N días − 1 h». Era un defecto de las pruebas, no de la aplicación; se corrigieron.

### 4.2 Motor de visión (heredado, no modificado)

- **Filtro OneEuro** (`docs/ablacion/resultados.md`): reduce el jitter del ángulo entre 19 % y 50 % según el ejercicio (sentadilla −33 %, flexión −50 % en la desviación estándar de la diferencia de ángulo entre cuadros). En sentadilla el conteo no cambia (8 = 8); en flexión pasa de 14 a 4 en ese entorno.
- **Límite conocido, y corregido en la documentación:** `push1.mp4` **no tiene «4 repeticiones reales»**: es un compilado con más de 14 flexiones. El motor solo cuenta las de extensión completa y el resultado varía por entorno (4, 6 o 7). No hay falsos positivos, pero sí repeticiones válidas sin contar. **Decisión clínica abierta:** si se exige extensión completa.

### 4.3 Conexión del domicilio (HU-28 y HT-27)

Medido con Chrome real y una conexión **emulada** (Toxiproxy), no con casas reales (`docs/medicion_caudal.md`):

| Perfil emulado | fps antes | fps después | Repeticiones contadas en 30 s (video de 14) |
|---|---|---|---|
| Sin límite | 19,3 | 19,6 | 14 |
| Fibra 100 Mbps | 13,9 | 19,7 | 14 |
| Cable 20 Mbps | 8,3 | 17,0 | 14 |
| ADSL 3 Mbps | 4,3 | 16,5 | **6** |
| Rural 1 Mbps | 2,0 | 11,5 | **0** |

La conexión se sostiene sin cortes hasta el perfil rural y los cuadros por segundo suben entre 2 y 5 veces. **Pero el conteo es correcto solo hasta «cable»**:
el motor arma la sesión tras 8 cuadros seguidos en la postura inicial (no por tiempo), y con menos de ~20 cuadros por segundo pierde repeticiones.
El video de prueba (sentadillas seguidas) es el caso más exigente; con una persona mayor que hace «sentarse y pararse» con pausa podría comportarse mejor,
pero **eso no está comprobado**.

- `[PENDIENTE: medición en 2 o 3 domicilios reales con ?medir=1; cierra el criterio «contrastar con una conexión domiciliaria real».]`
- **Decisión abierta que toca el motor:** pasar el re-armado de «8 cuadros» a «0,3 segundos». Es la única forma de que el conteo no dependa de la conexión. Alternativa (plan B): video comprimido, ~0,6–1,2 Mbit/s.

### 4.4 Alertas de calidad (HU-33)

El **control** (`squat2.mp4`, 8 sentadillas correctas) **no dispara ninguna alerta** (asimetría máxima 7,1° contra el umbral de 15°): las alertas callan cuando
corresponde. La otra mitad —que **disparen** cuando la repetición está mal hecha— **no se pudo comprobar**: no existen videos de ejecuciones deficientes.
El script, el manifiesto y las pruebas están listos; falta grabar los 8 videos de `docs/validacion_alertas.md`.
`[PENDIENTE: grabar los 8 videos con un voluntario y consentimiento por escrito, y correr scripts/validar_alertas.py.]`

Los umbrales de las alertas son **heurísticas propias**, no valores de la literatura clínica.

### 4.5 Accesibilidad de la persona mayor (HT-07, HU-16)

Criterio: WCAG 2.2 AA más exigencias propias (contraste 7:1, texto de 24 px, objetivos de 72 px, máximo dos acciones por pantalla). Se comprueba en tres capas
automáticas (contraste y tamaños calculados, conteo de acciones y vocabulario, **axe-core en Chrome real** sobre todo el recorrido). axe encontró un contraste insuficiente
que los cálculos no veían y se corrigió.

**Lo que la automatización no reemplaza y no se hizo:** probar con una persona mayor real, escuchar la lectura con un lector de pantalla (NVDA, VoiceOver, TalkBack) y
probar la voz en español con el parlante de un equipo de casa. `[PENDIENTE: ver §5.]`

### 4.6 Seguridad

`docs/seguridad_controles.md` alinea el código con los controles tecnológicos de **ISO/IEC 27001:2022 (Anexo A)** y lo verifica contra **OWASP ASVS 5.0**, con la prueba que respalda cada control.
**No es una certificación** (ISO 27001 certifica organizaciones, no programas). En cada envío corren `ruff`, `bandit`, `semgrep`, `gitleaks` sobre todo el historial y `pip-audit`.

Controles implementados y probados: acceso por rol y por fila en la base; contraseñas con scrypt; sesión `HttpOnly`/`SameSite`/8 h; CSP estricta; CSRF en todo POST (una prueba
recorre todas las rutas); canal de cámara solo con sesión y atado al dominio; auditoría de solo agregar; borrado lógico de pacientes; reporte PDF solo para el kinesiólogo a cargo.
Un hallazgo de semgrep (el enlace de acceso se armaba con la cabecera `Host`) se corrigió.

**Abierto:** HTTPS en un despliegue real, derechos del titular y plazos de conservación (Ley 21.719), respaldos, prueba dinámica (OWASP ZAP) y monitoreo de la auditoría.

## 5. Pruebas con usuarios (HU-34)

**Estado: no realizadas.** El protocolo, el consentimiento (borrador), la pauta del kinesiólogo y las planillas están listos (`docs/pruebas_usuarios/`), y `scripts/resumir_pruebas.py`
aplica los criterios sin interpretar. **No hay ningún resultado, y este informe no los inventa.**

| Criterio | Regla | Resultado |
|---|---|---|
| C1. Meta comprometida | ≥ 3 personas mayores completan la cápsula | `[PENDIENTE]` |
| C2. Autonomía (S1) | ≥ 80 % logra solo las tareas 1, 3 y 8 | `[PENDIENTE]` |
| C3. Sin explicaciones repetidas | ninguna tarea necesita ayuda en más de una persona | `[PENDIENTE]` |
| C4. Lectura | nadie dice que no puede leer un texto | `[PENDIENTE]` |
| C5. Bloqueantes | ningún hallazgo bloqueante abierto | `[PENDIENTE]` |

**Supuestos del mapa de impacto:**

- **S1 — la pantalla accesible basta para que la persona mayor use el sistema sola:** `[PENDIENTE: se evalúa con las tareas 1, 3 y 8 de la pauta.]`
- **S2 — el refuerzo positivo sostiene la adherencia:** **una sola sesión no alcanza para afirmarlo ni negarlo.** En la sesión solo se observa si la persona entendió la felicitación. Para mirar la adherencia sostenida haría falta el piloto de dos semanas (opcional, con acuerdo del cliente). `[PENDIENTE: autorización y persona para el piloto.]`

`[PENDIENTE: quiénes, cuándo y dónde; lo agenda el equipo con el Hogar de Cristo. Después: llenar resultados.csv y hallazgos.csv, correr el resumen, corregir los bloqueantes y pegar aquí el resultado.]`

## 6. Manuales

`docs/manual/` contiene el manual de la **persona mayor** (y su acompañante), en lenguaje simple y con capturas de la aplicación real, y el del **kinesiólogo**, con un anexo del administrador.
Las capturas se generan con `scripts/capturar_manual.py` sobre datos de ejemplo inventados y se regeneraron tras el rediseño de las pantallas.
`[PENDIENTE: nombre y teléfono del kinesiólogo, que los entrega el Hogar de Cristo.]`

## 7. Decisiones que cambiaron el alcance

| Decisión | Quién | Consecuencia |
|---|---|---|
| **HU-36 (segundo factor) descartada** (22/10/2026) | Equipo | Riesgo aceptado para las cuentas clínicas, compensado con scrypt, límite de intentos, sesión de 8 h, auditoría y acceso por fila. `[PENDIENTE: avisar al cliente y reflejarlo en el Documento de Requisitos, que lo pide en RFN-2.]` |
| Cliente es Hogar de Cristo, no SENAMA | — | Documentos corregidos; SENAMA fue el cliente del proyecto de 2023 |
| El proyecto se llama **Kinemira** (antes Adult-Trainer) | Equipo | Renombre en el código y la interfaz, protegido con pruebas. El logo es hoy un sello dibujado con CSS. |
| El motor de visión no se toca | Equipo | Limita HU-28 (§4.3) y deja abierta la decisión de la flexión (§4.2) |
| Despliegue local | Equipo | El dominio y el servidor quedan para el cliente (HU-31) |
| La protección de ramas de GitHub no se usa | Equipo | El control es el CI en verde |

Cosas que el cliente debe definir y que hoy están como valores **provisionales y visibles**: los días sin actividad que se consideran abandono (hoy 7), las frases de la guía por voz,
los tiempos por ejercicio (marcados `PENDIENTE_VALIDAR`) y qué ejercicios no son aptos para cada limitación (la tabla nace vacía; la carga el administrador).

## 8. Limitaciones

1. **Nada se probó con personas mayores reales** (§5). Todo lo que dice «usable por la persona mayor» está respaldado por criterios y herramientas automáticas, no por una persona.
2. **Ninguna medición en un domicilio real** (§4.3). Los perfiles de red son emulaciones.
3. **El conteo depende de los cuadros por segundo** en conexiones lentas (ADSL y rural) por una regla del motor que no se cambió.
4. **Las alertas de calidad no se validaron con repeticiones mal hechas** (§4.4).
5. **El despliegue con HTTPS no existe todavía**: sin él la cámara no funciona fuera de `localhost`. Hay configuración (Caddy, certificado automático) y pasos documentados, pero falta el dominio, el servidor y la base de producción.
6. La voz usa la API del navegador: depende de que el equipo tenga una voz en español. Todo lo que se dice también aparece escrito.

## 9. Trabajo futuro

- Cerrar lo externo al código (§10): dominio y servidor, grabar las repeticiones deficientes, medir en domicilios, probar con personas.
- Decidir con el cliente si el re-armado del motor pasa a tiempo (0,3 s) y si se exige extensión completa en flexiones.
- Segundo factor de autenticación si el cliente lo exige.
- Derechos del titular, plazos de conservación y respaldos (Ley 21.719); prueba dinámica con OWASP ZAP tras desplegar.
- Subtítulos en los videos de demostración (WCAG 1.2.2) cuando el cliente entregue los reales.
- Aporte B (equilibrio y riesgo de caída): **no se implementó ni se define un umbral**, porque no hay datos temporales ni referencia clínica para calibrarlo; un número inventado sería irresponsable (`docs/trabajo_futuro.md`).

## 10. Pendientes que no dependen del código

| Pendiente | Responsable | Afecta |
|---|---|---|
| Agendar pruebas con ≥ 3 personas mayores y el kinesiólogo; firmar consentimientos | Equipo + Hogar de Cristo | HU-34, §5 |
| Dominio, servidor con puertos 80 y 443, base de producción | Hogar de Cristo / equipo | HU-31 |
| Grabar los 8 videos de repeticiones mal hechas (con consentimiento) | Equipo + voluntario | HU-33 |
| Medir con `?medir=1` en 2–3 domicilios | Equipo | HU-28 |
| Umbral de abandono, frases de voz, tiempos por ejercicio, ejercicios no aptos | Cliente (kinesiólogo) | HU-24, HU-18, HU-11 |
| Nombre y teléfono del kinesiólogo para el manual | Cliente | HU-35 |
| Videos demostrativos de las alertas | Cliente | HU-14 |
| Decisión del motor (re-armado por tiempo; extensión completa) | Equipo + cliente | HU-28 |
| Avisar al cliente del descarte de HU-36 y actualizar el Documento de Requisitos | Equipo | RFN-2 |
| Carta de aprobación firmada (`carta_aprobacion.md`) | Cliente | Cierre |
| Logo definitivo | Equipo / cliente | Marca |

## Anexo A. Dónde está cada cosa

| Tema | Documento |
|---|---|
| Qué cambió y cómo se verificó, entrada por entrada | `docs/registro_cambios.md` |
| Decisiones de arquitectura | `docs/decisiones_arquitectura.md` |
| Canal de cámara en tiempo real | `docs/canal_tiempo_real.md` |
| Caudal y conexión del domicilio | `docs/medicion_caudal.md`, `docs/caudal/` |
| Validación de alertas | `docs/validacion_alertas.md` |
| Seguridad (ISO 27001 / ASVS) | `docs/seguridad_controles.md` |
| Accesibilidad | `docs/accesibilidad.md`, `docs/pauta_prueba_persona_mayor.md` |
| Publicación con certificado | `docs/despliegue.md` |
| Filtro OneEuro (ablación) | `docs/ablacion/resultados.md` |
| Trabajo futuro | `docs/trabajo_futuro.md` |
| Pruebas con usuarios | `docs/pruebas_usuarios/` |
| Manuales | `docs/manual/` |

## Anexo B. Cómo reproducir las cifras de este informe

```bash
supabase start && eval "$(supabase status -o env | sed 's/^/export /')"
SUPABASE_TEST_SERVICE_KEY="$SERVICE_ROLE_KEY" SUPABASE_TEST_ANON_KEY="$ANON_KEY" \
SUPABASE_TEST_JWT_SECRET="$JWT_SECRET" SUPABASE_ANON_KEY="$ANON_KEY" pytest -m "not vision and not e2e"   # 1250 pasan
node --test tests/js/*.test.js                                                                           # 97 pasan
pytest -m vision                                                                                         # 15 pasan
E2E=1 pytest tests/e2e                                                                                   # Chrome real (16 pruebas)
python scripts/resumir_pruebas.py                                                                        # §5, cuando haya datos
```
