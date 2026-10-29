# Fuentes del informe de Avance 1

Por cada sección del informe se indica de qué archivos, commits o respuestas del equipo salió la información. Las rutas son relativas a `~/Escritorio/proyectoVision/` (repositorio de documentos, rama `documentos-avance`). El repositorio de código está en `GerontoApp-Modular/GerontoApp-Modular/` (rama `proyecto4-senama`), abreviado como **[código]**.

Convenciones:

- **Repo**: dato leído directamente de un archivo o commit.
- **Equipo**: dato dicho por Juan Meneses en la conversación de trabajo (30/09/2026).
- **Análisis del equipo asistente**: inferencia, comparación o propuesta, no un dato del repositorio. Está declarada como tal en el informe.
- **[PENDIENTE]**: información que no consta en el repositorio ni fue entregada.

## Portada y resumen ejecutivo

| Dato | Fuente |
|---|---|
| Asignatura, universidad, profesor, integrantes, fecha de entrega (7/10/2026), 20 % de la nota | Enunciado de la tarea (Equipo) |
| Nombre del proyecto «Adult-Trainer — Trainer for Senior Citizens (3rd Age)» | `paper/Acta_Acuerdo_AdultTrainer.pdf` (portada); `proyecto 4/base.pdf` |
| Cliente Hogar de Cristo y contraparte Rodrigo Romo | `proyecto 4/base.pdf`; Acta; `Analisis-Problema_A_Lectura-del-encargo.pdf` sección 05; Equipo |
| 22 RF, 10 RNF, 44 historias, 174 puntos, 6 sprints | Acta; `jira/backlog.json` (suma calculada) |

## 1. Descripción del cliente y contexto

| Dato | Fuente |
|---|---|
| Programa Más Adultos Mayores Autovalentes, riesgos de caídas, dismovilidad, atrofia, úlceras; objetivo «ejercicios y control kinesiológico» | `proyecto 4/base.pdf` (carta del cliente, 28/08/2026); Acta sección «Contexto» |
| Cobertura profesional limitada | Acta sección «Contexto» |
| SENAMA ya no es cliente; corrección de documentos | commit `a88bfce`; `Analisis-Problema_A…pdf` sección 05 |
| Marca SENAMA en la interfaz | Capturas de pantalla del 30/09/2026 (`capturas/`); `app/static/assets/senama*.png` [código] |
| Cronología 2023–2026 | `git log` de ambos repositorios (`01e7b5a`, `5f1f618`, `c459fa1`, `a6f9670`, `2ea3680`, `4e53bfa`, `df3569e`, `1b3c981`, `b1b2e88`, `a88bfce`, `509168a`); `docs/registro_cambios.md` [código]; `informe_estado_adult_trainer.md` |
| Inicio de Proyecto IV el 17/08/2026 | `proyecto 4/2. Planificación Proyecto IVprofesor.pdf` |
| Usuario de setenta años o más, cámara común | `Analisis-Problema_A…pdf` sección 03, posición 4 |
| Sin servidor, instalación local en el PC del cliente | Equipo |
| Datos institucionales (sede, cobertura, personas atendidas) | **[PENDIENTE]** |

## 2. Planteamiento del problema

| Dato | Fuente |
|---|---|
| Problema, capas, dolor por actor | `Analisis-Problema_A…pdf` secciones 01 y 02; `Analisis-Problema_Sintesis.pdf` |
| Deficiencias del sistema heredado (Registros sin escritura, ejercicio no viene de la rutina, rutinas vacías, roles, seguridad) | `informe_estado_adult_trainer.md` (N2, N3, N4, D3); Acta sección «Descripción del problema». Verificado en código: `app/controllers.py` no inserta en `Registros` [código]; `supabase/migrations/20260707000000_init_schema.sql` (RLS deshabilitado, contraseñas en texto plano) [código] |
| Ejercicio elegido a mano en la pantalla de cámara | `app/templates/views/kine/cam.html` (selector) [código]; captura de pantalla |
| Resultados de visión (jitter −33 % a −50 %; conteo 14 a 4; 0 falsas alarmas) | `Analisis-Problema_Sintesis.pdf` sección 03; `docs/ablacion/resultados.md` [código] |
| Verificación solo con video o puntos sintéticos | `Analisis-Problema_Sintesis.pdf`; `docs/trabajo_futuro.md` [código] |
| Guía por voz básica existente (hallazgo) | `app/static/js/camara.js` líneas 366–402 y 688–714 [código]; `git log -S"speechSynthesis"` señala el commit `2ea3680` (29/07/2026) |
| Criterio de éxito | `Analisis-Problema_A…pdf` sección 04 |

## 3. Solución: alternativas y elección

| Dato | Fuente |
|---|---|
| La alternativa elegida (extender el sistema existente) | Acta sección «Descripción de la solución»; Análisis del problema (Síntesis, sección 04) |
| Alternativas B y C, y la descartada por sensores | **Análisis del equipo asistente** (permitido por la tarea); la restricción «sin sensores» viene de `Analisis-Problema_A…pdf` posición 4 |
| Comparación de costo, complejidad, plazo y viabilidad | **Análisis del equipo asistente**, cualitativo, sobre 17 semanas (plan del profesor) y 174 puntos (`jira/backlog.json`) |
| Versiones fijadas, imagen por digest, SHA-256 del modelo | `requirements.txt`, `Dockerfile`, `app/models/descargar_modelo.sh` [código]; commit `509168a` |
| Trazabilidad verificable | `paper/verificar_coherencia.py`; `jira/backlog.json` (`_meta.trazabilidad`) |
| Modos supervisado y autoguiado | Acta sección «Descripción de la solución» |

## 4. Título, alcances y objetivos

| Dato | Fuente |
|---|---|
| Título | Acta (portada); respuesta del equipo («9 sí») |
| Alcance incluido | Acta (requisitos de alto nivel y plan de trabajo) |
| No incluye: motor congelado | Acta («que no se modifica»); `jira/backlog.json` (E1: «sin modificar app/functions.py») |
| No incluye: equilibrio/sway | `docs/trabajo_futuro.md` sección 2; `docs/contexto_equipo_proyecto4.md` sección 2.3 [código] |
| No incluye: sensores, app móvil | Carta del cliente y análisis (cámara común); RNF-04 (aplicación web) |
| No incluye: servidor remoto | Equipo |
| No incluye: validación clínica formal | **Criterio del equipo asistente**, marcado `[PENDIENTE]` para confirmar con el cliente |
| Objetivos específicos y su vínculo a sprints y requisitos | Acta (plan de trabajo y trazabilidad); `jira/backlog.json`. La redacción en infinitivo es del equipo asistente |

## 5. Metodología

| Dato | Fuente |
|---|---|
| Scrum, proyecto `SCRUM`, sitio Atlassian | `jira/backlog.json` (`_meta`); Equipo |
| Redmine, 57 peticiones, instancia | `redmine/README.md` |
| Definition of Ready, refinamiento de sprints 3 a 6 | `jira/backlog.json` (`_meta.nota`) |
| Ciclos, fechas y entregables | Acta (tabla «Plan de trabajo comprometido») |
| Historias y puntos por sprint | `jira/backlog.json` (calculado por conteo y suma) |
| Ceremonias de Scrum aún no iniciadas; validación desde fines de noviembre | Equipo |
| Instancias de validación (23/11, 30/11, HU-34) | Plan del profesor (semanas 14 y 15); Acta (hitos); `jira/backlog.json` (HU-34) |
| Roles Scrum y revisiones intermedias | **[PENDIENTE]** |

## 6. Carta Gantt

| Dato | Fuente |
|---|---|
| Fechas de sprints y de Fase 0 | Acta; `redmine/README.md`; `redmine/gantt_adult_trainer.csv` |
| Fechas de trabajo realizado | `git log` (repositorio de documentos y de código); `docs/registro_cambios.md` [código] |
| Hitos del ramo | Acta (tabla «Hitos de entrega»); plan del profesor. El Avance 1 el 07/10 lo dio el Equipo; el Acta lo fecha el 28/09 |
| Reparto de puntos entre integrantes | `jira/backlog.json` (campo `responsable`) |
| Que ningún sprint se ha ejecutado | Equipo |

## 7. Requerimientos

| Dato | Fuente |
|---|---|
| Requisitos de alto nivel, RF-1 a RF-22 y RFN-1 a RFN-10, y sus descripciones | Acta secciones II («Requisitos del sistema»); `paper/contenido_requisitos.py` |
| Historias asociadas a cada requisito | Acta (Anexo de trazabilidad); `jira/backlog.json` (campo `requisitos`) |
| Requisitos ya implementados (RF-07, RF-08, RF-15, RNF-04, RNF-05) | `jira/backlog.json` (`_meta.requisitos_cubiertos_por_base`) |
| Estado «parcial» de RF-01, RF-02, RF-04, RF-09, RNF-07 | Revisión del código y del repositorio por el equipo asistente (`controllers.py`, `models.py`, `camara.js`, `registro_cambios.md`) |
| Subsistemas SS-01 a SS-05 y asignación de cada requisito | **Análisis del equipo asistente**, a partir de la estructura de `app/` y de las épicas de `jira/backlog.json`; conserva el subsistema «SS» como nomenclatura de este informe |
| Normalización de identificadores (RF-01, RNF-01) | Equipo («6 sí, normaliza a lo que pida la pauta») |
| Prioridad | **Derivada del sprint** (regla explícita en el informe); los documentos no la definen. Autorizado por el Equipo («sí a lo demás») |

## 8. Modelo de contexto

| Dato | Fuente |
|---|---|
| Actores y flujos del nivel 0 | `proyecto 4/diagrama-contexto/DiagramaContexto_AdultTrainer_skill.html` (diagrama previo del equipo); Acta |
| Cámara y selector de cámara | RF-15; `app/static/js/camara.js` [código] |
| Segundo factor con aplicación autenticadora | `jira/backlog.json` (HU-36) |
| Subsistemas y flujos internos del nivel 1 | **Análisis del equipo asistente**; flujos consistentes con los RF y con `app/socket_events.py` [código] |

## 9. Casos de uso

| Dato | Fuente |
|---|---|
| Actores | Acta (RF-1); `app/models.py` (roles) [código] |
| Catálogo y flujos de CU-01 a CU-13 | **Análisis del equipo asistente**, derivado de RF-01 a RF-22 y de los criterios de las historias en `jira/backlog.json` |
| Estado (implementado, parcial, planificado) | Revisión del código; `controllers.py`, `cam.html` [código] |
| Flujos alternativos de CU-08 (sin persona, varias personas, error de cuadro) | `docs/contexto_equipo_proyecto4.md` sección 2; `app/socket_events.py` (`error_frame`) [código] |
| Persona mayor sin segundo factor | Acta (RNF-2); `jira/backlog.json` (HU-12) |

## 10. Diagramas de interacción, estados y despliegue

| Dato | Fuente |
|---|---|
| Secuencia de evaluación: eventos `iniciar_sesion`, `sesion_lista`, `frame`, `frame_procesado`, cierre en `disconnect` | `app/socket_events.py` [código] |
| Registro de sesión (mensaje 10) | HU-04 en `jira/backlog.json` (planificado) |
| Secuencia de ejecución autoguiada | **Propuesta**, derivada de RF-18 a RF-21 y HU-15, HU-18, HU-21 |
| Estados de la sesión, umbrales de 8 y 15 cuadros | `app/functions.py` líneas 142–156 y 1194–1240 [código] |
| Estados de la cápsula | **Propuesta del equipo asistente**, derivada de RF-17 y RF-18 |
| Nodos, versiones y puertos del despliegue | `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `supabase/config.toml` (puerto 54321, PostgreSQL 17), `supabase --version` (2.109.0), `docker --version` (29.7.2) [código] |
| Cámara solo en contexto seguro | HU-31 en `jira/backlog.json` |
| Sin servidor; despliegue local; alojamiento pendiente | Equipo; **[PENDIENTE]** |
| Exclusión del diagrama de comunicación | **Decisión del equipo asistente**, justificada en el informe |

## 11. BPM

| Dato | Fuente |
|---|---|
| Proceso AS-IS | `Analisis-Problema_A…pdf` (secciones 01 y 02) y `Analisis-Problema_Sintesis.pdf`; el Equipo indicó que no hay más información. Reconstrucción por validar |
| Proceso TO-BE | **Propuesta**, derivada del plan de trabajo del Acta (secuencia de sprints) y de los casos de uso |

## 12. Prototipo

| Dato | Fuente |
|---|---|
| Capturas 1 a 8 | Aplicación real, levantada el 30/09/2026 con `docker compose up` y `supabase start` desde el repositorio de código, con `supabase/seed.sql` como datos de prueba |
| Mockups M1 a M4 | Creados para este informe (`mockups/*.html`); coherentes con RF-04, 11, 12, 14, 16 a 22 y con RNF-09 (`jira/backlog.json`, HU-16) |
| Marca SENAMA y texto de relleno | Observación directa de las capturas |

## 13. Herramientas

| Dato | Fuente |
|---|---|
| Versiones | `requirements.txt`, `Dockerfile`, `supabase/config.toml` [código] |
| Justificaciones de Flask, MediaPipe, OpenCV, OneEuro, Supabase, Docker, Socket.IO | `docs/contexto_equipo_proyecto4.md` sección 3 [código] |
| Voz con `speechSynthesis`, TOTP (RFC 6238) | `jira/backlog.json` (HU-18, HU-36) |
| Redmine 3.x sin API REST | `redmine/README.md` |
| Jira, GitHub | `jira/backlog.json`; `git remote -v` [código] |
| `diagram-design`, `python-docx` | Instrucción del Equipo |
| Biblioteca TOTP, algoritmo de cifrado, integración continua, certificado | **[PENDIENTE]** |

## 14. Validación con el cliente

| Dato | Fuente |
|---|---|
| El cliente firmó los requisitos | Equipo |
| Fecha y copia del documento firmado | **[PENDIENTE]** |
| La versión del repositorio es pre-firma | `paper/Acta_Acuerdo_AdultTrainer.pdf` (portada) |
| Cambios locales sin confirmar en el documento de requisitos | `git status` del repositorio de documentos (`M proyecto 4/Documento_Requisitos_AdultTrainer.docx`) |
| Plantilla de acta de validación | Elaborada para este informe |

## 15. Conclusiones

| Dato | Fuente |
|---|---|
| Descubrimientos 1, 5, 6, 7 | Análisis del problema (Síntesis); `paper/verificar_coherencia.py`; migración inicial |
| Descubrimiento 2 (voz ya existente) | Revisión de `camara.js` y de `git log -S`; contraste con `informe_estado_adult_trainer.md`, `contexto_equipo_proyecto4.md` y el Acta |
| Descubrimiento 3 (rastros de SENAMA) | Capturas; `git branch`; `contexto_equipo_proyecto4.md` |
| Descubrimiento 4 (cámara y HTTPS) | HU-31 en `jira/backlog.json` |
| Trabajo futuro | `docs/trabajo_futuro.md`; HU-33, HU-31; memoria del equipo sobre el nombre de la rama |

## Diagramas

Los once diagramas (`diagramas/*.html` y `.png`) se generaron con la skill `diagram-design`, variante minimal light, paleta por defecto, y pasaron su verificación automática (`scripts/self_check.py`). Los PNG se exportaron a 2x con Firefox en modo headless, porque Playwright no está instalado en la máquina y la skill no instala dependencias por sí sola.
