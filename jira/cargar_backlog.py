#!/usr/bin/env python3
"""Carga el backlog de Adult-Trainer en Jira desde jira/backlog.json.

POR QUÉ POR API Y NO POR LA INTERFAZ: son 7 épicas, 35 historias y del orden
de 60 subtareas, cada una con descripción técnica. A mano son horas de clics;
por importación CSV no se puede, porque en un proyecto gestionado por el
equipo el importador no expone el campo de jerarquía (ni Epic Link ni
Parent) — se comprobó el 07/09/2026. La API sí lo permite.

USO:
    export JIRA_EMAIL="tu-correo@ejemplo.com"
    export JIRA_TOKEN="el token de id.atlassian.com/manage-profile/security/api-tokens"
    python cargar_backlog.py --dry-run     # muestra qué haría, sin escribir
    python cargar_backlog.py               # crea de verdad

ES IDEMPOTENTE: antes de crear busca por título dentro del proyecto. Si la
historia ya existe, la salta en vez de duplicarla, así que se puede volver a
ejecutar sin ensuciar el tablero.
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SITIO = "https://adult-treiner.atlassian.net"
PROYECTO = "SCRUM"
BACKLOG = Path(__file__).resolve().parent / "backlog.json"


# ---------------------------------------------------------------------------
# Cliente HTTP mínimo (sin dependencias externas)
# ---------------------------------------------------------------------------
class Jira:
    def __init__(self, email, token):
        cred = base64.b64encode(f"{email}:{token}".encode()).decode()
        self.headers = {
            "Authorization": f"Basic {cred}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _pedir(self, metodo, ruta, cuerpo=None):
        url = f"{SITIO}{ruta}"
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(url, data=datos, headers=self.headers, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                crudo = resp.read().decode()
                return json.loads(crudo) if crudo else {}
        except urllib.error.HTTPError as e:
            detalle = e.read().decode()
            raise SystemExit(f"\nError {e.code} en {metodo} {ruta}\n{detalle}\n")

    def get(self, ruta):
        return self._pedir("GET", ruta)

    def post(self, ruta, cuerpo):
        return self._pedir("POST", ruta, cuerpo)

    def put(self, ruta, cuerpo):
        return self._pedir("PUT", ruta, cuerpo)


# ---------------------------------------------------------------------------
# Formato de descripción (Atlassian Document Format)
# ---------------------------------------------------------------------------
def parrafo(texto):
    return {"type": "paragraph", "content": [{"type": "text", "text": texto}]}


def encabezado(texto):
    return {
        "type": "heading",
        "attrs": {"level": 3},
        "content": [{"type": "text", "text": texto}],
    }


def lista(items):
    return {
        "type": "bulletList",
        "content": [
            {"type": "listItem", "content": [parrafo(i)]} for i in items
        ],
    }


def descripcion_historia(h):
    """Arma la descripción: la historia, las consideraciones técnicas y los
    criterios de aceptación. Es lo que un desarrollador necesita leer para
    saber qué construir y con qué tecnología."""
    contenido = [parrafo(h["historia"])]
    if h.get("tecnico"):
        contenido.append(encabezado("Consideraciones técnicas"))
        contenido.append(parrafo(h["tecnico"]))
    if h.get("criterios"):
        contenido.append(encabezado("Criterios de aceptación"))
        contenido.append(lista(h["criterios"]))
    if h.get("requisitos"):
        contenido.append(encabezado("Requisitos que cubre"))
        contenido.append(parrafo(", ".join(h["requisitos"]) +
                                 " — Documento de Requisitos de Adult-Trainer"))
    meta = f"Épica {h['epica']} · Sprint {h['sprint']} · {h['puntos']} pts · {h['responsable']}"
    contenido.append(parrafo(meta))
    return {"type": "doc", "version": 1, "content": contenido}


def descripcion_simple(texto):
    return {"type": "doc", "version": 1, "content": [parrafo(texto)]}


# ---------------------------------------------------------------------------
# Descubrimiento del proyecto (los identificadores varían por instalación)
# ---------------------------------------------------------------------------
def descubrir(j):
    campos = j.get("/rest/api/3/field")
    ids = {}
    for c in campos:
        nombre = c.get("name", "").lower()
        if nombre == "sprint":
            ids["sprint"] = c["id"]
        elif nombre in ("story point estimate", "story points"):
            ids["puntos"] = c["id"]

    meta = j.get(
        f"/rest/api/3/issue/createmeta?projectKeys={PROYECTO}&expand=projects.issuetypes"
    )
    if not meta.get("projects"):
        raise SystemExit(f"No se encontró el proyecto {PROYECTO}.")
    tipos = {t["name"].lower(): t["id"] for t in meta["projects"][0]["issuetypes"]}

    # En este proyecto el tipo de nivel historia se llama "Feature", no "Story".
    for candidato in ("feature", "story", "historia", "tarea", "task"):
        if candidato in tipos:
            ids["tipo_historia"] = tipos[candidato]
            ids["tipo_historia_nombre"] = candidato
            break
    for candidato in ("epic", "épica", "epica"):
        if candidato in tipos:
            ids["tipo_epica"] = tipos[candidato]
            break
    for candidato in ("subtask", "subtarea", "sub-task", "subtarea"):
        if candidato in tipos:
            ids["tipo_subtarea"] = tipos[candidato]
            break

    faltan = [k for k in ("tipo_historia", "tipo_epica") if k not in ids]
    if faltan:
        raise SystemExit(f"No se pudieron resolver los tipos: {faltan}. Tipos disponibles: {list(tipos)}")
    return ids


def buscar_por_titulo(j, titulo):
    """Idempotencia: si ya existe una incidencia con ese título exacto en el
    proyecto, se devuelve su clave para no duplicarla."""
    jql = f'project = {PROYECTO} AND summary ~ "\\"{titulo}\\""'
    r = j.post("/rest/api/3/search/jql", {"jql": jql, "maxResults": 5, "fields": ["summary"]})
    for issue in r.get("issues", []):
        if issue["fields"]["summary"].strip() == titulo.strip():
            return issue["key"]
    return None


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="no escribe, solo muestra")
    ap.add_argument("--actualizar", action="store_true",
                    help="reescribe la descripción de las historias que ya existen "
                         "(por ejemplo, para propagar la trazabilidad de requisitos)")
    args = ap.parse_args()

    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_TOKEN")
    if not (email and token):
        raise SystemExit(
            "Faltan credenciales.\n"
            "  export JIRA_EMAIL='tu-correo@ejemplo.com'\n"
            "  export JIRA_TOKEN='...'   (id.atlassian.com/manage-profile/security/api-tokens)"
        )

    datos = json.loads(BACKLOG.read_text(encoding="utf-8"))
    epicas = datos["epicas"]
    historias = datos["historias"]

    n_sub = sum(len(h.get("subtareas", [])) for h in historias)
    print(f"Backlog: {len(epicas)} épicas, {len(historias)} historias, {n_sub} subtareas.")
    print(f"Puntos totales: {sum(h['puntos'] for h in historias)}")
    if args.dry_run:
        for h in historias:
            print(f"  S{h['sprint']} {h['ref']:7} {h['puntos']:2}pts {h['responsable']:15} {h['titulo']}")
            for s in h.get("subtareas", []):
                print(f"          └─ {s}")
        return

    j = Jira(email, token)
    ids = descubrir(j)
    print(f"Tipo historia: {ids['tipo_historia_nombre']} · campo puntos: {ids.get('puntos', '(no encontrado)')}")

    # --- Épicas -----------------------------------------------------------
    clave_epica = {}
    for e in epicas:
        titulo = f"{e['ref']} - {e['nombre']}"
        existente = buscar_por_titulo(j, titulo)
        if existente:
            clave_epica[e["ref"]] = existente
            print(f"  = {titulo} (ya existía: {existente})")
            continue
        campos = {
            "project": {"key": PROYECTO},
            "issuetype": {"id": ids["tipo_epica"]},
            "summary": titulo,
            "description": descripcion_simple(e["descripcion"]),
        }
        r = j.post("/rest/api/3/issue", {"fields": campos})
        clave_epica[e["ref"]] = r["key"]
        print(f"  + {r['key']}  {titulo}")

    # --- Historias --------------------------------------------------------
    for h in historias:
        existente = buscar_por_titulo(j, h["titulo"])
        if existente:
            if args.actualizar:
                campos_nuevos = {"description": descripcion_historia(h)}
                if ids.get("puntos"):
                    campos_nuevos[ids["puntos"]] = h["puntos"]
                campos_nuevos["labels"] = [
                    f"sprint-{h['sprint']}", f"epica-{h['epica'].lower()}",
                    "habilitador" if h.get("tipo") == "habilitador" else "historia",
                ]
                j.put(f"/rest/api/3/issue/{existente}", {"fields": campos_nuevos})
                print(f"  ~ {existente}  {h['titulo']}  (descripción al día)")
            else:
                print(f"  = {h['titulo']} (ya existía: {existente})")
            continue
        campos = {
            "project": {"key": PROYECTO},
            "issuetype": {"id": ids["tipo_historia"]},
            "summary": h["titulo"],
            "description": descripcion_historia(h),
            "labels": [f"sprint-{h['sprint']}", f"epica-{h['epica'].lower()}",
                       "habilitador" if h.get("tipo") == "habilitador" else "historia"],
        }
        if h["epica"] in clave_epica:
            campos["parent"] = {"key": clave_epica[h["epica"]]}
        if ids.get("puntos"):
            campos[ids["puntos"]] = h["puntos"]

        r = j.post("/rest/api/3/issue", {"fields": campos})
        clave = r["key"]
        print(f"  + {clave}  {h['titulo']}")

        # --- Subtareas ----------------------------------------------------
        if not ids.get("tipo_subtarea"):
            continue
        for s in h.get("subtareas", []):
            sub = {
                "project": {"key": PROYECTO},
                "issuetype": {"id": ids["tipo_subtarea"]},
                "parent": {"key": clave},
                "summary": s[:250],
            }
            rs = j.post("/rest/api/3/issue", {"fields": sub})
            print(f"      └─ {rs['key']}  {s[:70]}")

    print("\nListo. Falta asignar las historias a cada sprint en el tablero: la "
          "etiqueta sprint-N de cada una indica a cuál va.")


if __name__ == "__main__":
    main()
