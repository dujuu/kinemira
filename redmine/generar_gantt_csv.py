#!/usr/bin/env python3
"""Genera el CSV de la carta Gantt de Adult-Trainer para importar en Redmine.

Redmine no acepta una carta Gantt como imagen: la dibuja a partir de las
peticiones que tengan fecha de inicio y fecha fin. Este script produce esas
peticiones desde jira/backlog.json, para que el Gantt de Redmine y el tablero
de Jira cuenten la misma historia y no se separen.

Estructura: una fase por sprint (tarea contenedora), las historias colgando de
su fase, y los hitos del calendario del ramo como peticiones de un dia.

Las fechas de cada historia se reparten DENTRO de su sprint, en dos carriles
paralelos (uno por persona) y proporcionalmente a los puntos: asi el Gantt
muestra el paralelismo real del equipo en vez de barras identicas apiladas.
"""
import csv, json
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BACKLOG = json.loads((RAIZ / "jira" / "backlog.json").read_text(encoding="utf-8"))
SALIDA = RAIZ / "redmine" / "gantt_adult_trainer.csv"

SPRINTS = {
    1: ("Sprint 1 - Cimientos y ciclo cerrado", date(2026,9,21),  date(2026,10,4),
        "Montar la red de seguridad (pruebas, integracion continua, capas) y hacer que una sesion de ejercicio deje rastro: hoy se ejecuta y se pierde."),
    2: ("Sprint 2 - Capsulas de entrenamiento", date(2026,10,5),  date(2026,10,18),
        "El kinesiologo pasa de asignar ejercicios sueltos a prescribir una secuencia completa, y su ficha de paciente queda utilizable."),
    3: ("Sprint 3 - Ejecucion autoguiada",      date(2026,10,19), date(2026,11,1),
        "Que alguien que no es kinesiologo pueda ejecutar una capsula de principio a fin. Es el sprint que decide el proyecto."),
    4: ("Sprint 4 - Acompanamiento y seguridad",date(2026,11,2),  date(2026,11,15),
        "Convertir la evaluacion en acompanamiento: voz, correccion y refuerzo positivo. Y cerrar la seguridad de las cuentas."),
    5: ("Sprint 5 - Seguimiento y publicacion", date(2026,11,16), date(2026,11,29),
        "Cerrar el circulo del kinesiologo, sacar el sistema del computador del box y validar lo que hasta ahora solo estaba comprobado por codigo."),
    6: ("Sprint 6 - Validacion y entrega",      date(2026,11,30), date(2026,12,14),
        "Probar con personas mayores reales, corregir lo que aparezca y cerrar formalmente con el cliente y con el ramo."),
}

FASE0 = ("Fase 0 - Analisis y planificacion", date(2026,8,17), date(2026,9,20), 100,
         "Levantamiento del problema, alcance, objetivos, requisitos, modelo de analisis y planificacion. Corresponde a las semanas 1 a 4 del ramo.")

HITOS = [
    ("HITO - Firma del cliente aceptando los requisitos", date(2026,9,13)),
    ("HITO - Informe plan de proyecto (avance 1)",        date(2026,9,28)),
    ("HITO - Informe de avance 2 y rubrica",              date(2026,10,19)),
    ("HITO - Informe de avance 3",                        date(2026,11,9)),
    ("HITO - Pruebas y presentacion del producto al cliente", date(2026,11,23)),
    ("HITO - Entrega tecnica y carta de aprobacion del cliente", date(2026,11,30)),
    ("HITO - Informe final",                              date(2026,12,7)),
    ("HITO - Feria de proyecto",                          date(2026,12,14)),
]

def repartir(historias, ini, fin):
    """Repartir historias en el rango, proporcional a puntos. Devuelve
    [(historia, inicio, fin)]. Un dia minimo por historia."""
    total = sum(h["puntos"] for h in historias) or 1
    dias = (fin - ini).days + 1
    out, cursor = [], ini
    for i, h in enumerate(historias):
        d = max(1, round(dias * h["puntos"] / total))
        f = cursor + timedelta(days=d - 1)
        if i == len(historias) - 1 or f > fin:
            f = fin
        out.append((h, cursor, f))
        cursor = f + timedelta(days=1)
        if cursor > fin:
            cursor = fin
    return out

filas = []
def fila(uid, padre, tipo, asunto, desc, ini, fin, pct=0):
    filas.append({
        "Id": uid, "Tarea padre": padre or "", "Tipo": tipo,
        "Asunto": asunto, "Descripcion": desc,
        "Fecha de inicio": ini.isoformat(), "Fecha fin": fin.isoformat(),
        "Realizado": pct,
    })

# Fase 0 (ya ejecutada)
fila("F0", "", "Feature", FASE0[0], FASE0[4], FASE0[1], FASE0[2], FASE0[3])

# Sprints con sus historias
for n, (nombre, ini, fin, meta) in SPRINTS.items():
    uid = f"F{n}"
    hs = [h for h in BACKLOG["historias"] if h["sprint"] == n]
    pts = sum(h["puntos"] for h in hs)
    fila(uid, "", "Feature", nombre,
         f"{meta}\n\nObjetivo del sprint. {len(hs)} historias, {pts} puntos.", ini, fin)
    # dos carriles paralelos, uno por persona
    for quien in ("Juan", "Andrea", "Juan y Andrea"):
        propias = [h for h in hs if h["responsable"] == quien]
        for h, i, f in repartir(propias, ini, fin):
            desc = h["historia"]
            if h.get("tecnico"):
                desc += "\n\nConsideraciones tecnicas: " + h["tecnico"]
            if h.get("criterios"):
                desc += "\n\nCriterios de aceptacion:\n- " + "\n- ".join(h["criterios"])
            if h.get("requisitos"):
                desc += "\n\nRequisitos que cubre: " + ", ".join(h["requisitos"])
            desc += f"\n\n({h['puntos']} puntos - responsable sugerido: {h['responsable']})"
            fila(h["ref"], uid, "Feature", h["titulo"], desc, i, f)

# Hitos
for i, (nombre, cuando) in enumerate(HITOS, 1):
    fila(f"H{i}", "", "Support", nombre,
         "Hito del calendario del ramo Proyecto IV 2026.", cuando, cuando)

COLUMNAS = ["Id","Tarea padre","Tipo","Asunto","Descripcion",
            "Fecha de inicio","Fecha fin","Realizado"]

def escribir(ruta, filas):
    with ruta.open("w", newline="\n", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS, lineterminator="\n")
        w.writeheader(); w.writerows(filas)

escribir(SALIDA, filas)

# Los dos cortes que se importan, en orden. El importador de Redmine no resuelve
# referencias internas para la jerarquia: la segunda pasada necesita el id real
# que devolvio la primera, por eso ID_FASE se completa despues de importarla.
ID_FASE = {"F0": 6189, "F1": 6190, "F2": 6191, "F3": 6192,
           "F4": 6193, "F5": 6194, "F6": 6195}
contenedores = [f for f in filas if not f["Tarea padre"]]
historias_csv = []
for f in filas:
    if f["Tarea padre"]:
        f = dict(f)
        f["Tarea padre"] = str(ID_FASE.get(f["Tarea padre"], f["Tarea padre"]))
        historias_csv.append(f)
escribir(SALIDA.with_name("paso1_fases_hitos.csv"), contenedores)
escribir(SALIDA.with_name("paso2_historias.csv"), historias_csv)

print(f"{SALIDA}  ->  {len(filas)} peticiones")
print(f"  paso1_fases_hitos.csv: {len(contenedores)}   paso2_historias.csv: {len(historias_csv)}")
print(f"  fases: {1+len(SPRINTS)}   historias: {len(filas)-1-len(SPRINTS)-len(HITOS)}   hitos: {len(HITOS)}")
