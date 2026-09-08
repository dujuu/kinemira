# Carta Gantt en Redmine

Redmine no acepta una carta Gantt como imagen: la dibuja a partir de las
peticiones que tienen fecha de inicio y fecha fin. Por eso lo que se sube es el
plan convertido en peticiones.

Instancia: `http://pomerape.uta.cl/redmine`
Proyecto: `trainer-senior-citizens-3rd-age` (id interno **302**)
Gantt: `/projects/trainer-senior-citizens-3rd-age/issues/gantt`

## Qué hay cargado (57 peticiones)

| IDs | Contenido |
|-----|-----------|
| #6189 | Fase 0 — Análisis y planificación (17/08 → 20/09, 100 %) |
| #6190 – #6195 | Sprints 1 a 6 (21/09 → 14/12) |
| #6196 – #6203 | Los 8 hitos del ramo |
| #6204 – #6245 | Las 42 historias, cada una como subtarea de su sprint |

## Cómo regenerarlo

```bash
python3 redmine/generar_gantt_csv.py      # lee jira/backlog.json
```

Produce `gantt_adult_trainer.csv` con las 57 filas. Los archivos
`paso1_fases_hitos.csv` y `paso2_historias.csv` son los dos cortes que se
importan, en ese orden.

## Cómo importarlo (dos pasadas)

Esta instalación es Redmine 3.x y **no tiene API REST habilitada** (no hay clave
en `/my/account`), así que la única vía es la importación CSV de la interfaz:
*Peticiones → Importar*.

1. **Pasada 1** — subir `paso1_fases_hitos.csv` (fases e hitos, sin padre).
2. **Pasada 2** — subir `paso2_historias.csv`. La columna `Tarea padre` debe
   llevar los **id numéricos reales** que devolvió la pasada 1, no las
   referencias internas (`F1`, `F2`…): esta versión no tiene campo de "id
   único" para resolver referencias dentro del mismo archivo.

### Tres trampas que cuestan un intento fallido

- En el paso de opciones hay que cambiar a mano el separador a **Coma** y la
  codificación a **UTF-8**; por defecto vienen `;` e ISO-8859-15.
- **El formulario de mapeo se recarga por AJAX cada vez que cambia *Proyecto* o
  *Tipo*, y borra los demás desplegables.** Hay que fijar primero Proyecto,
  esperar, después Tipo, esperar, y recién entonces el resto de los campos.
  Si no, la importación falla con «Asunto no puede estar en blanco» en todas
  las filas.
- **El importador ignora la columna `Tarea padre`** aunque el desplegable
  exista. La jerarquía se arma después, en bloque, desde la lista de
  peticiones: seleccionar las historias de un sprint → clic derecho →
  *Tarea padre*. Una vez por sprint.
