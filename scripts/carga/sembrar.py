"""Siembra (y limpia) datos de prueba de carga en la base LOCAL: K kinesiólogos con N pacientes cada uno.

Todo lo que crea lleva el prefijo ``carga-`` / ``Carga `` para poder borrarlo sin tocar nada más:

    python scripts/carga/sembrar.py sembrar --kines 5 --pacientes 10 --salida /ruta/plan.json
    python scripts/carga/sembrar.py limpiar

Nunca contra producción: lee el ``.env`` del repositorio (la base de desarrollo en 127.0.0.1) y se niega a seguir si la URL no es local.
El archivo de salida trae enlaces de ingreso y claves de prueba; no se versiona (va a la carpeta temporal).
"""

import argparse
import json
import os
import sys
from datetime import date, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)

from dotenv import dotenv_values  # noqa: E402
from supabase import create_client  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.repositories import Repositorio  # noqa: E402
from app.services import acceso_paciente  # noqa: E402

PREFIJO = "carga-"
CLAVE_KINE = "carga-kine-12345"
LOTE = 200


def _repo():
    ajustes = dotenv_values(os.path.join(RAIZ, ".env"))
    url = ajustes["SUPABASE_URL"]
    if not any(h in url for h in ("127.0.0.1", "localhost")):
        sys.exit(f"Me niego: la base no es local ({url.split('//')[-1].split('/')[0]}).")
    return Repositorio(create_client(url, ajustes["SUPABASE_SERVICE_ROLE_KEY"])), ajustes["FLASK_SECRET_KEY"]


def _por_lotes(tabla, filas):
    salida = []
    for i in range(0, len(filas), LOTE):
        salida += tabla.insert(filas[i:i + LOTE]).execute().data
    return salida


def sembrar(kines, pacientes, salida):
    repo, secreto = _repo()
    t = repo._tabla
    if t("Usuarios").select("id").like("username", f"{PREFIJO}%").limit(1).execute().data:
        sys.exit("Ya hay datos de carga: corre primero `limpiar`.")
    ninguna = t("Limitaciones").select("id").eq("nombre", "Ninguna").execute().data[0]["id"]
    clave = hash_password(CLAVE_KINE)
    ejercicio = t("Ejercicios").insert({"nombre": "Carga sentadilla", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                                        "tipo_evaluacion": "squat", "descripcion": "Dobla las rodillas."}).execute().data[0]["id"]
    usuarios = _por_lotes(t("Usuarios"), [{"username": f"{PREFIJO}k{k}", "password": clave, "rol": "Kinesiologo",
                                           "nombre_completo": f"Carga Kine {k}"} for k in range(kines)])
    plan = {"kines": [], "ejercicio": ejercicio}
    fichas, hoy = [], date.today()
    capsulas = {}
    for u in usuarios:
        capsulas[u["id"]] = repo.guardar_capsula(None, u["id"], {"nombre": "Carga cápsula", "objetivo": "fuerza", "notas": "", "items": [
            {"fk_id_ejercicio": ejercicio, "series": 1, "cantidad": 10, "descanso_seg": 0, "nivel": None, "apoyo": None, "tobillera_kg": None}]})
    for u in usuarios:
        for j in range(pacientes):
            fichas.append({"fk_id_kinesiologo": u["id"], "fk_id_limitacion": ninguna, "nombre_completo": f"Carga {u['username']} P{j}"})
    filas = _por_lotes(t("Pacientes"), fichas)
    _por_lotes(t("AsignacionesCapsula"), [{"fk_id_capsula": capsulas[p["fk_id_kinesiologo"]], "fk_id_paciente": p["id_paciente"],
                                           "fecha_inicio": (hoy - timedelta(days=1)).isoformat(),
                                           "fecha_termino": (hoy + timedelta(days=30)).isoformat(), "frecuencia_semanal": 3} for p in filas])
    clave_paciente = hash_password("no-se-usa-12345")
    _por_lotes(t("Usuarios"), [{"username": f"paciente-{p['id_paciente']}", "password": clave_paciente, "rol": "Paciente",
                                "nombre_completo": p["nombre_completo"], "fk_id_paciente": p["id_paciente"]} for p in filas])
    codigos = {p["id_paciente"]: acceso_paciente.generar_codigo() for p in filas}
    _por_lotes(t("AccesosPaciente"), [{"fk_id_paciente": p["id_paciente"], "huella": acceso_paciente.huella(codigos[p["id_paciente"]], secreto),
                                       "expira_en": (hoy + timedelta(days=30)).isoformat() + "T00:00:00+00:00"} for p in filas])
    por_kine = {u["id"]: {"usuario": u["username"], "clave": CLAVE_KINE, "pacientes": []} for u in usuarios}
    for p in filas:
        por_kine[p["fk_id_kinesiologo"]]["pacientes"].append({"id": p["id_paciente"], "codigo": codigos[p["id_paciente"]]})
    plan["kines"] = list(por_kine.values())
    with open(salida, "w") as f:
        json.dump(plan, f)
    os.chmod(salida, 0o600)
    print(f"Sembrados {len(usuarios)} kinesiólogos y {len(filas)} pacientes -> {salida}")


def limpiar():
    repo, _ = _repo()
    t = repo._tabla
    kines = [u["id"] for u in t("Usuarios").select("id").like("username", f"{PREFIJO}%").execute().data]
    ids = []
    for k in kines:
        ids += [p["id_paciente"] for p in t("Pacientes").select("id_paciente").eq("fk_id_kinesiologo", k).execute().data]
    for i in range(0, len(ids), LOTE):
        trozo = ids[i:i + LOTE]
        for tabla, columna in (("Registros", "fk_id_paciente"), ("AsignacionesCapsula", "fk_id_paciente"),
                               ("AccesosPaciente", "fk_id_paciente")):
            t(tabla).delete().in_(columna, trozo).execute()
        t("Usuarios").delete().in_("fk_id_paciente", trozo).execute()
        t("Pacientes").delete().in_("id_paciente", trozo).execute()
    if kines:
        t("Capsulas").delete().in_("fk_id_usuario", kines).execute()
    t("Usuarios").delete().like("username", f"{PREFIJO}%").execute()
    t("Ejercicios").delete().eq("nombre", "Carga sentadilla").execute()
    print(f"Limpiado: {len(kines)} kinesiólogos, {len(ids)} pacientes.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("sembrar")
    a.add_argument("--kines", type=int, required=True)
    a.add_argument("--pacientes", type=int, required=True)
    a.add_argument("--salida", required=True)
    s.add_parser("limpiar")
    args = p.parse_args()
    sembrar(args.kines, args.pacientes, args.salida) if args.cmd == "sembrar" else limpiar()
