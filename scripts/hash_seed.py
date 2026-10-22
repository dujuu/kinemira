"""Reemplaza por hash las contraseñas en texto plano de la tabla Usuarios.

Uso (desde la raíz del proyecto):
    venv/bin/python scripts/hash_seed.py            # simulacro, no escribe
    venv/bin/python scripts/hash_seed.py --apply    # aplica los cambios

Lee SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY del entorno o de .env. Nunca imprime
contraseñas ni hashes. app/auth.py se carga por ruta (importlib) para no
arrancar la aplicación Flask.
"""

import argparse
import importlib.util
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar_auth():
    spec = importlib.util.spec_from_file_location("auth_standalone", RAIZ / "app" / "auth.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def leer_env(ruta):
    """Parser simple de KEY=VALUE; las variables ya definidas tienen prioridad."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip("\"'"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--dry-run", action="store_true", help="solo informa (por defecto)")
    grupo.add_argument("--apply", action="store_true", help="escribe los hashes en la base")
    args = parser.parse_args()

    leer_env(RAIZ / ".env")
    try:
        url, clave = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    except KeyError as falta:
        sys.exit(f"Falta la variable {falta} (entorno o .env).")

    from supabase import create_client
    auth = cargar_auth()
    cliente = create_client(url, clave)

    filas = cliente.table("Usuarios").select("id,password").execute().data or []
    pendientes = [
        f for f in filas
        if isinstance(f.get("password"), str) and f["password"] and not auth.is_hashed(f["password"])
    ]
    print(f"Usuarios: {len(filas)}; con contraseña sin hashear: {len(pendientes)}.")

    if not args.apply:
        print("Simulacro: no se escribió nada. Use --apply para aplicar.")
        return

    for fila in pendientes:
        nuevo = auth.hash_password(fila["password"])
        cliente.table("Usuarios").update({"password": nuevo}).eq("id", fila["id"]).execute()
    print(f"Actualizados: {len(pendientes)}.")


if __name__ == "__main__":
    main()
