"""Carga en la base LOCAL un paciente de demostración con cápsula, tres semanas de actividad y un código de acceso, para mostrar el sistema.

Son **datos de ejemplo inventados** («Paciente de demostración»): sirven para que la evolución, la adherencia, el historial y el reporte
no salgan vacíos en una presentación. No son resultados reales de nadie y hay que decirlo al mostrarlos. Reutiliza los datos de
``scripts/capturar_manual.py`` (mismo paciente, cápsula y registros) con otro nombre y otra marca, para no mezclarse con las capturas del manual.

    python scripts/cargar_demo.py            # crea (o rehace) el paciente de demostración y muestra su código de acceso
    python scripts/cargar_demo.py --borrar   # lo elimina

Requiere ``supabase start`` con las migraciones y el seed, y el ``.env`` apuntando a esa base. El código de acceso de la persona mayor vence a
los 30 días y solo sirve con el mismo ``FLASK_SECRET_KEY`` del ``.env``; para otro código, desde la ficha del paciente (Programa → «Generar acceso»).
"""

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

import capturar_manual as M  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from supabase import create_client  # noqa: E402

from app.repositories import Repositorio  # noqa: E402

M.NOMBRE = "Paciente de demostración"
M.MARCA = "[demostracion]"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--borrar", action="store_true", help="elimina el paciente de demostración y lo que se creó con él")
    args = ap.parse_args()
    ajustes = dotenv_values(RAIZ / ".env")
    repo = Repositorio(create_client(ajustes["SUPABASE_URL"], ajustes["SUPABASE_SERVICE_ROLE_KEY"]))
    ejemplo = M.Ejemplo(repo, ajustes, None)
    ejemplo.borrar()
    if args.borrar:
        print("Paciente de demostración eliminado.")
        return
    ejemplo.crear()
    ids = ejemplo.ids
    print(f"Paciente de demostración creado (id {ids['paciente']}), a cargo del kinesiólogo «kine».")
    print(f"Código de acceso de la persona mayor (vence en 30 días): {ids['codigo']}")
    print("Pantalla de la persona mayor: http://127.0.0.1:5000/ingreso  (o directo: /ingreso/<código>)")


if __name__ == "__main__":
    main()
