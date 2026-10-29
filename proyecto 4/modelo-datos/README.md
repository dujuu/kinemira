# Modelo Entidad-Relación — Adult-Trainer (Proyecto 4)

Modelo de datos **objetivo** del sistema: el esquema que debe existir al cierre del
semestre para que los 22 requisitos funcionales del documento de requisitos sean
implementables. No es el esquema actual.

Punto de partida real: `GerontoApp-Modular/supabase/migrations/20260707000000_init_schema.sql`
(7 tablas). Este modelo lo lleva a **17 tablas / 139 atributos / 29 claves foráneas**.

## Archivos

| Archivo | Para qué | Con qué se abre |
|---|---|---|
| `MER_AdultTrainer.drawio` | **Diagrama principal**, ya diagramado en 5 columnas | draw.io / diagrams.net, o VS Code con la extensión de abajo |
| `MER_AdultTrainer.dbml` | Fuente de texto del modelo | dbdiagram.io (gratis, diagrama automático) |
| `MER_AdultTrainer.sql` | DDL PostgreSQL con CHECK, UNIQUE e índices | Lucidchart (*Import Data → ERD from SQL*), DBeaver, Supabase |
| `MER_AdultTrainer.mmd` | Mismo modelo en Mermaid | GitHub, Obsidian, VS Code |
| `MER_AdultTrainer_preview.png` | Vista rápida para pegar en el informe | cualquier visor |

## Extensión de VS Code

La que buscas es **Draw.io Integration** (`hediet.vscode-drawio`): abre y edita los
`.drawio` dentro del editor, con el mismo lienzo de diagrams.net y sin salir a la web.
Instalar con:

```
code --install-extension hediet.vscode-drawio
```

Luego basta con hacer doble clic en `MER_AdultTrainer.drawio`. Guarda en el mismo XML,
así que el archivo sigue sirviendo en draw.io y en Git (el diff es legible).

Alternativas, buscándolas por nombre en el panel de extensiones:

- **ERD Editor** (dineug) — editor visual de MER que exporta SQL y PNG.
- **DBML** (Matt Meyers) — resaltado del `.dbml`; el diagrama se ve en dbdiagram.io.
- **Markdown Preview Mermaid Support** (bierner) — previsualiza el `.mmd`.

## Herramientas gratuitas fuera de VS Code

- **draw.io / diagrams.net** — *Archivo → Abrir desde → Dispositivo*, elegir el `.drawio`.
- **dbdiagram.io** — pegar el contenido del `.dbml`; diagrama automático, exporta a PNG/PDF/SQL.
- **Lucidchart** — plan gratuito: *Import Data → ERD from SQL*, cargar el `.sql`.

## Qué agrega este modelo sobre el esquema actual

| Brecha del sistema actual | Cómo la cierra el modelo |
|---|---|
| Las rutinas se crean vacías | `RutinaEjercicio` (RF-5) |
| Nada queda registrado al cerrar la pantalla | `Sesiones` + `Registros` con métricas (RF-10, RF-7) |
| No existe la cápsula de entrenamiento | `Capsulas`, `CapsulaEjercicio`, `AsignacionesCapsula` (RF-16, RF-17) |
| La persona mayor no es usuaria | rol `PersonaMayor` y `Pacientes.fk_id_usuario` (RF-18) |
| Limitación fija (dos booleanos) | `Limitaciones` como catálogo + `PacienteLimitacion` (RF-3) |
| Sin aviso de ejercicio no apto | `EjercicioLimitacion.apto` (RF-14) |
| Retroalimentación solo correctiva y visual | `Retroalimentaciones` con `tipo` y `canal` (RF-8, RF-20, RF-21) |
| Sin seguimiento ni plan de mejora | `Observaciones` y `Reportes` (RF-22, RF-12) |
| Contraseñas en texto plano | `password_hash`, `mfa_habilitado`, `mfa_secret` (RFN-1, RFN-2) |
| Sin trazabilidad de cambios | `Bitacora` (RFN-7) |

## Trazabilidad requisito → tabla

| RF | Tablas |
|---|---|
| RF-1, RF-13 | `Usuarios` |
| RF-2 | `Pacientes` |
| RF-3 | `Limitaciones`, `PacienteLimitacion` |
| RF-4 | `Ejercicios` |
| RF-5 | `Rutinas`, `RutinaEjercicio` |
| RF-6 | `Ejercicios.clave_motor_vision`, `Registros.fk_id_capsula_ejercicio` |
| RF-7, RF-10 | `Registros` |
| RF-8, RF-20, RF-21 | `Retroalimentaciones` |
| RF-9 | `Retroalimentaciones.canal` |
| RF-11 | `Sesiones` + `Registros` (índices de historial) |
| RF-12 | `Reportes` |
| RF-14 | `EjercicioLimitacion` |
| RF-15 | no persiste: preferencia de la interfaz |
| RF-16 | `Capsulas`, `CapsulaEjercicio` |
| RF-17, RF-18 | `AsignacionesCapsula`, `Pacientes.fk_id_usuario` |
| RF-19 | `Sesiones.modo`, `Sesiones.estado` |
| RF-22 | `Observaciones` |

## Verificación

- El `.sql` se ejecutó sobre PostgreSQL 16 real: crea las 17 tablas y las 29 claves
  foráneas sin errores, con todas las restricciones CHECK aceptadas.
- El `.dbml` fue validado con el parser oficial `@dbml/cli` (`dbml2sql --postgres`).
- El `.mmd` fue renderizado con `mermaid-cli` (de ahí sale el PNG).
- El `.drawio` es XML sin comprimir y bien formado, sin aristas huérfanas.

Los cuatro archivos se generan desde una sola fuente, así que describen el mismo modelo.

- [Generador](generar_mer.py) — `python3 generar_mer.py` regenera los cuatro archivos desde la definición única del modelo.
