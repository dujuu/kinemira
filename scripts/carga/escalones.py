"""Corre varios escalones de carga seguidos: en cada uno levanta el servidor tal como el contenedor (gunicorn 1 worker, 50 hilos, o lo que se pida),
corre el generador y lo apaga. Un informe JSON por escalón en ``--salida``.

    python scripts/carga/escalones.py --plan plan.json --salida carpeta --escalones 1x5,1x10,5x10 [--duracion 30 --rampa 15]

``KxN`` = K kinesiólogos con N pacientes cada uno, todos a la vez. Solo local, puerto 5055.
"""

import argparse
import os
import subprocess
import sys
import time

import httpx

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PUERTO = 5055


def levantar(workers, threads, log):
    from dotenv import dotenv_values
    ajustes = dotenv_values(os.path.join(RAIZ, ".env"))
    entorno = {k: v for k, v in os.environ.items() if k not in ("FLASK_SECRET_KEY",) and not k.startswith("SUPABASE_")}
    entorno.update({k: v for k, v in ajustes.items() if k.startswith("SUPABASE_") or k == "FLASK_SECRET_KEY"})
    # El generador entra miles de veces desde una sola IP: el freno por IP se mide aparte (ver docs/pruebas_de_carga.md).
    entorno["LIMITE_LOGIN_IP"] = entorno["LIMITE_INGRESO_IP"] = "100000 per minute"
    proceso = subprocess.Popen([sys.executable, "-m", "gunicorn", "--worker-class", "gthread", "--workers", str(workers),
                                "--threads", str(threads), "--bind", f"127.0.0.1:{PUERTO}", "app:app"],
                               cwd=RAIZ, env=entorno, stdout=log, stderr=subprocess.STDOUT)
    limite = time.monotonic() + 40
    while time.monotonic() < limite:
        try:
            if httpx.get(f"http://127.0.0.1:{PUERTO}/login", timeout=1).status_code == 200:
                return proceso
        except httpx.HTTPError:
            time.sleep(0.3)
    proceso.terminate()
    sys.exit("El servidor no arrancó")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--plan", required=True)
    a.add_argument("--salida", required=True)
    a.add_argument("--escalones", required=True)
    a.add_argument("--duracion", default="30")
    a.add_argument("--rampa", default="15")
    a.add_argument("--workers", type=int, default=1)
    a.add_argument("--threads", type=int, default=50)
    a.add_argument("--etiqueta", default="actual")
    args = a.parse_args()
    os.makedirs(args.salida, exist_ok=True)
    for esc in args.escalones.split(","):
        k, n = esc.split("x")
        nombre = f"{args.etiqueta}_{k}x{n}"
        with open(os.path.join(args.salida, f"{nombre}.servidor.log"), "w") as log:
            srv = levantar(args.workers, args.threads, log)
            try:
                print(f"=== {nombre} ({int(k) * int(n)} pacientes) ===", flush=True)
                subprocess.run([sys.executable, os.path.join(RAIZ, "scripts", "carga", "generar.py"), "--plan", args.plan,
                                "--url", f"http://127.0.0.1:{PUERTO}", "--kines", k, "--pacientes", n, "--duracion", args.duracion,
                                "--rampa", args.rampa, "--pid-servidor", str(srv.pid),
                                "--salida", os.path.join(args.salida, f"{nombre}.json")],
                               stdout=open(os.path.join(args.salida, f"{nombre}.txt"), "w"), check=False)
            finally:
                srv.terminate()
                try:
                    srv.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    srv.kill()
        time.sleep(3)


if __name__ == "__main__":
    main()
