"""Generador de carga de Kinemira: kinesiólogos navegando y pacientes haciendo una serie con cámara simulada.

    python scripts/carga/generar.py --plan plan.json --url http://127.0.0.1:5055 --duracion 30 --rampa 20 \
        --pid-servidor 12345 --salida informe.json

Cada paciente hace lo que hace una persona real: abre su enlace, entra, pide el token de la serie, abre el WebSocket con la cookie de su zona,
manda cuadros JPEG de una sentadilla grabada (como el navegador: como mucho 20 por segundo y 2 en vuelo, esperando respuestas) y cierra
guardando. Cada kinesiólogo inicia sesión y revisa panel, pacientes y cápsulas mientras dura la prueba.

Solo contra un servidor LOCAL. Limitaciones: el generador y el servidor comparten máquina (compiten por CPU) y los cuadros son los
mismos 120 JPEG en bucle, no una cámara real. Ver docs/pruebas_de_carga.md.
"""

import argparse
import json
import multiprocessing as mp
import os
import random
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FPS_MAX, EN_VUELO = 20, 2          # lo que hace transporte.js (fpsMax 24, 1 a 3 cuadros en vuelo)
CSRF = re.compile(r'name="csrf-token" content="([^"]+)"')


def extraer_cuadros(destino, cuantos=120):
    """Cuadros de squat2.mp4 igual que la cámara falsa de las pruebas E2E: 640x480, sin deformar."""
    os.makedirs(destino, exist_ok=True)
    video = os.path.join(RAIZ, "app", "static", "videos", "squat2.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", "scale=-2:480,pad=640:480:(ow-iw)/2:0,fps=30",
                    "-frames:v", str(cuantos), "-q:v", "3", os.path.join(destino, "c%03d.jpg")], check=True)
    return sorted(os.path.join(destino, f) for f in os.listdir(destino) if f.endswith(".jpg"))


class Medidas:
    """Latencias por etiqueta y contadores de eventos de un proceso; se vuelca a JSON para unir todos los procesos."""

    def __init__(self):
        self.lat, self.cuenta, self.fallas, self.fps, self.integridad = {}, {}, [], [], []
        self._l = threading.Lock()

    def tiempo(self, etiqueta, ms):
        with self._l:
            self.lat.setdefault(etiqueta, []).append(ms)

    def contar(self, clave, n=1):
        with self._l:
            self.cuenta[clave] = self.cuenta.get(clave, 0) + n

    def falla(self, quien, que):
        with self._l:
            self.fallas.append(f"{quien}: {que}"[:240])
            self.cuenta["fallas"] = self.cuenta.get("fallas", 0) + 1

    def a_dict(self):
        return {"lat": self.lat, "cuenta": self.cuenta, "fallas": self.fallas[:200], "fps": self.fps, "integridad": self.integridad}


def _http(sesion, medidas, etiqueta, metodo, url, **kw):
    t0 = time.perf_counter()
    r = sesion.request(metodo, url, timeout=60, allow_redirects=kw.pop("allow_redirects", True), **kw)
    medidas.tiempo(etiqueta, (time.perf_counter() - t0) * 1000)
    medidas.contar(f"http_{r.status_code // 100}xx")
    if r.status_code == 429:
        medidas.contar("http_429")
    return r


def paciente(base, p, cuadros, duracion, medidas, nombre):
    import requests
    import socketio

    s = requests.Session()
    try:
        r = _http(s, medidas, "ingreso GET", "GET", f"{base}/ingreso/{p['codigo']}")
        token = CSRF.search(r.text)
        if r.status_code != 200 or not token:
            return medidas.falla(nombre, f"ingreso GET {r.status_code}")
        r = _http(s, medidas, "ingreso POST", "POST", f"{base}/ingreso/{p['codigo']}", headers={"X-CSRFToken": token.group(1)},
                  allow_redirects=False)
        if r.status_code != 302:
            return medidas.falla(nombre, f"ingreso POST {r.status_code}")
        r = _http(s, medidas, "inicio /mi", "GET", f"{base}/mi")
        r = _http(s, medidas, "sesion /mi/sesion", "GET", f"{base}/mi/sesion")
        csrf = CSRF.search(r.text)
        if r.status_code != 200 or not csrf:
            return medidas.falla(nombre, f"/mi/sesion {r.status_code}")
        r = _http(s, medidas, "token de serie", "POST", f"{base}/mi/sesion/token", json={"indice": 0, "serie": 1},
                  headers={"X-CSRFToken": csrf.group(1)})
        if r.status_code != 200:
            return medidas.falla(nombre, f"token {r.status_code} {r.text[:80]}")
        serie = r.json()["token"]
    except Exception as e:
        return medidas.falla(nombre, f"preparación: {type(e).__name__} {e}")

    estado = {"enviados": 0, "respondidos": 0, "t": {}, "listo": threading.Event(), "caida": False}
    io = socketio.Client(reconnection=False)
    cookies = "; ".join(f"{c.name}={c.value}" for c in s.cookies)

    @io.on("sesion_lista")
    def _(_datos):
        estado["listo"].set()

    @io.on("error_sesion")
    def _(datos):
        medidas.contar("error_sesion")
        medidas.falla(nombre, f"error_sesion {datos}")
        estado["listo"].set()

    @io.on("error_frame")
    def _(_datos):
        medidas.contar("error_frame")
        estado["respondidos"] += 1          # el servidor descartó ese cuadro: ya no está en vuelo

    @io.on("frame_procesado")
    def _(datos):
        n = estado["respondidos"] = estado["respondidos"] + 1
        t0 = estado["t"].pop(n, None)
        medidas.tiempo("cuadro ida y vuelta", (time.perf_counter() - t0) * 1000 if t0 else 0)
        medidas.tiempo("cuadro backend", datos.get("tiempo_backend_ms", 0))

    @io.on("disconnect")
    def _():
        estado["caida"] = True

    try:
        t0 = time.perf_counter()
        io.connect(f"{base}/?zona=paciente", headers={"Cookie": cookies}, transports=["websocket"], wait_timeout=30)
        medidas.tiempo("websocket conectar", (time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter()
        io.emit("iniciar_sesion", {"token": serie, "usar_filtro": True, "modo_overlay": True})
        if not estado["listo"].wait(30):
            return medidas.falla(nombre, "iniciar_sesion sin respuesta en 30 s")
        medidas.tiempo("iniciar_sesion", (time.perf_counter() - t0) * 1000)
        inicio = proximo = time.perf_counter()
        i = 0
        while time.perf_counter() - inicio < duracion and not estado["caida"]:
            ahora = time.perf_counter()
            if estado["enviados"] - estado["respondidos"] < EN_VUELO and ahora >= proximo:
                estado["enviados"] += 1
                estado["t"][estado["enviados"]] = ahora
                with open(cuadros[i % len(cuadros)], "rb") as f:
                    io.emit("frame", f.read())
                i += 1
                proximo = max(proximo + 1 / FPS_MAX, ahora - 1 / FPS_MAX)
            else:
                time.sleep(0.002)
        transcurrido = time.perf_counter() - inicio
        medidas.fps.append(round(estado["respondidos"] / transcurrido, 2))
        t0 = time.perf_counter()
        ack = io.call("finalizar_sesion", timeout=60)
        medidas.tiempo("guardar (finalizar_sesion)", (time.perf_counter() - t0) * 1000)
        medidas.integridad.append({"paciente": p["id"], "guardado": bool(ack and ack.get("guardado"))})
        if not (ack and ack.get("guardado")):
            medidas.falla(nombre, f"no se guardó: {ack}")
        io.disconnect()
    except Exception as e:
        medidas.falla(nombre, f"websocket: {type(e).__name__} {e}")
    finally:
        if io.connected:
            io.disconnect()


def kinesiologo(base, k, hasta, medidas, nombre):
    import requests

    s = requests.Session()
    try:
        r = _http(s, medidas, "kine login GET", "GET", f"{base}/login")
        token = CSRF.search(r.text).group(1)
        r = _http(s, medidas, "kine login POST", "POST", f"{base}/login", data={"nombreUsuario": k["usuario"], "password": k["clave"]},
                  headers={"X-CSRFToken": token}, allow_redirects=False)
        if r.status_code != 302:
            return medidas.falla(nombre, f"login {r.status_code}")
    except Exception as e:
        return medidas.falla(nombre, f"login: {type(e).__name__} {e}")
    while time.time() < hasta:
        for etiqueta, ruta in (("kine inicio", "/kinesiologo_main"), ("kine panel", "/panel"), ("kine pacientes", "/pacientes"),
                               ("kine cápsulas", "/capsulas"),
                               ("kine ficha de paciente", f"/paciente/{random.choice(k['pacientes'])['id']}")):
            try:
                r = _http(s, medidas, etiqueta, "GET", f"{base}{ruta}")
                if r.status_code != 200:
                    medidas.falla(nombre, f"{ruta} {r.status_code}")
                    continue
                # Aislamiento: en cualquier pantalla del kine no puede aparecer un paciente de OTRO kine.
                ajenos = {m for m in re.findall(r"Carga (carga-k\d+) P\d+", r.text) if m != k["usuario"]}
                if ajenos:
                    medidas.contar("FUGA_de_datos")
                    medidas.falla(nombre, f"{ruta} muestra pacientes de {sorted(ajenos)[:3]}")
            except Exception as e:
                medidas.falla(nombre, f"{ruta}: {type(e).__name__} {e}")
            time.sleep(random.uniform(1.5, 4))


def proceso(base, trabajos, cuadros, duracion, hasta, salida):
    """Un proceso con sus pacientes (cada uno en su hilo, entrando escalonado según su ``retraso``) y sus kinesiólogos."""
    medidas, hilos = Medidas(), []
    t0 = time.time()
    for t in trabajos:
        def correr(t=t):
            if t["tipo"] == "paciente":
                time.sleep(max(0, t0 + t["retraso"] - time.time()))
                paciente(base, t["datos"], cuadros, duracion, medidas, t["nombre"])
            else:
                kinesiologo(base, t["datos"], hasta, medidas, t["nombre"])
        h = threading.Thread(target=correr, daemon=True)
        hilos.append(h)
        h.start()
    for h in hilos:
        h.join()
    with open(salida, "w") as f:
        json.dump(medidas.a_dict(), f)


def _cpu_ticks(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            campos = f.read().rsplit(")", 1)[1].split()
        return int(campos[11]) + int(campos[12])
    except OSError:
        return None


def _hijos(pid):
    salida = [pid]
    try:
        with open(f"/proc/{pid}/task/{pid}/children") as f:
            for h in f.read().split():
                salida += _hijos(int(h))
    except OSError:
        pass
    return salida


def _rss_mb(pid):
    try:
        with open(f"/proc/{pid}/status") as f:
            for linea in f:
                if linea.startswith("VmRSS"):
                    return int(linea.split()[1]) / 1024
    except OSError:
        pass
    return 0


def _memoria_disponible_mb():
    with open("/proc/meminfo") as f:
        for linea in f:
            if linea.startswith("MemAvailable"):
                return int(linea.split()[1]) / 1024
    return 1e9


def muestrear(pid, parar, muestras, db, minimo_mb=2500):
    """Cada 2 s: CPU del servidor (100 = un núcleo), memoria, hilos, carga del equipo y conexiones a Postgres."""
    hz = os.sysconf("SC_CLK_TCK")
    previo, t_previo = {}, time.time()
    while not parar.is_set():
        time.sleep(2)
        pids = _hijos(pid)
        ahora = time.time()
        total = 0.0
        for p in pids:
            tk = _cpu_ticks(p)
            if tk is not None and p in previo:
                total += (tk - previo[p]) / hz / (ahora - t_previo) * 100
            if tk is not None:
                previo[p] = tk
        t_previo = ahora
        if _memoria_disponible_mb() < minimo_mb:
            # Freno: si el servidor se come la memoria del equipo se apaga ANTES de que el sistema mate otros procesos.
            for p in pids:
                try:
                    os.kill(p, 9)
                except OSError:
                    pass
            muestras.append({"t": round(ahora), "ABORTADO_POR_MEMORIA": True, "rss_mb": round(sum(_rss_mb(p) for p in pids)),
                             "cpu_servidor_pct": 0, "hilos": 0, "carga_equipo": os.getloadavg()[0], "pg_conexiones": None})
            print(f"ABORTADO: quedaban menos de {minimo_mb} MB de memoria libre", flush=True)
            return
        hilos = 0
        for p in pids:
            try:
                hilos += len(os.listdir(f"/proc/{p}/task"))
            except OSError:
                pass
        conexiones = None
        if db:
            try:
                conexiones = int(subprocess.run(["docker", "exec", db, "psql", "-U", "postgres", "-tAc",
                                                 "select count(*) from pg_stat_activity where datname='postgres'"],
                                                capture_output=True, text=True, timeout=10).stdout.strip())
            except Exception:
                pass
        muestras.append({"t": round(ahora), "cpu_servidor_pct": round(total, 1), "rss_mb": round(sum(_rss_mb(p) for p in pids)),
                         "hilos": hilos, "carga_equipo": os.getloadavg()[0], "pg_conexiones": conexiones})


def percentil(valores, q):
    v = sorted(valores)
    return round(v[min(len(v) - 1, int(len(v) * q))], 1) if v else None


def resumen(datos, muestras, args, n_pac, n_kines, segundos):
    lat = {}
    for etiqueta, v in datos["lat"].items():
        lat[etiqueta] = {"n": len(v), "p50": percentil(v, .5), "p95": percentil(v, .95), "p99": percentil(v, .99), "max": round(max(v), 1)}
    fps = datos["fps"]
    cpu = [m["cpu_servidor_pct"] for m in muestras]
    return {
        "escenario": {"kines": n_kines, "pacientes": n_pac, "pacientes_por_kine": n_pac // max(1, n_kines), "duracion_serie_s": args.duracion,
                      "rampa_s": args.rampa, "segundos_totales": round(segundos)},
        "pacientes_con_serie_completa": len(fps), "guardados_ok": sum(1 for i in datos["integridad"] if i["guardado"]),
        "fps_por_paciente": {"p5": percentil(fps, .05), "p50": percentil(fps, .5), "p95": percentil(fps, .95), "min": min(fps) if fps else None,
                             "bajo_8fps": sum(1 for f in fps if f < 8), "entre_8_y_15": sum(1 for f in fps if 8 <= f < 15),
                             "desde_15": sum(1 for f in fps if f >= 15)},
        "latencias_ms": lat, "contadores": datos["cuenta"],
        "servidor": {"cpu_pct_medio": round(statistics.mean(cpu), 1) if cpu else None, "cpu_pct_max": max(cpu) if cpu else None,
                     "rss_mb_max": max((m["rss_mb"] for m in muestras), default=None), "hilos_max": max((m["hilos"] for m in muestras), default=None),
                     "pg_conexiones_max": max((m["pg_conexiones"] or 0 for m in muestras), default=None),
                     "carga_equipo_max": round(max((m["carga_equipo"] for m in muestras), default=0), 1)},
        "abortado_por_memoria": any(m.get("ABORTADO_POR_MEMORIA") for m in muestras),
        "primeras_fallas": datos["fallas"][:15],
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--plan", required=True)
    a.add_argument("--url", required=True)
    a.add_argument("--duracion", type=float, default=30, help="segundos que dura la serie de cada paciente")
    a.add_argument("--rampa", type=float, default=20, help="los pacientes entran repartidos en estos segundos")
    a.add_argument("--por-proceso", type=int, default=40, help="pacientes por proceso del generador")
    a.add_argument("--kines", type=int, default=0, help="usar solo los primeros K kinesiólogos del plan (0 = todos)")
    a.add_argument("--pacientes", type=int, default=0, help="usar solo los primeros N pacientes de cada kinesiólogo (0 = todos)")
    a.add_argument("--pid-servidor", type=int, required=True)
    a.add_argument("--db", default="supabase_db_GerontoApp-Modular", help="contenedor de Postgres para contar conexiones ('' = no)")
    a.add_argument("--salida", required=True)
    args = a.parse_args()
    host = urlparse(args.url).hostname
    if host not in ("127.0.0.1", "localhost"):
        sys.exit(f"Me niego: {host} no es local.")
    plan = json.load(open(args.plan))
    if args.kines:
        plan["kines"] = plan["kines"][:args.kines]
    if args.pacientes:
        for k in plan["kines"]:
            k["pacientes"] = k["pacientes"][:args.pacientes]
    cuadros = extraer_cuadros(tempfile.mkdtemp(prefix="cuadros-"))
    pacientes = [(k["usuario"], p) for k in plan["kines"] for p in k["pacientes"]]
    random.shuffle(pacientes)
    trabajos_p = [{"tipo": "paciente", "datos": p, "nombre": f"{u}/{p['id']}", "retraso": i * args.rampa / max(1, len(pacientes))}
                  for i, (u, p) in enumerate(pacientes)]
    fin = time.time() + args.rampa + args.duracion + 8
    trabajos_k = [{"tipo": "kine", "datos": k, "nombre": k["usuario"]} for k in plan["kines"]]
    lotes = [trabajos_p[i:i + args.por_proceso] for i in range(0, len(trabajos_p), args.por_proceso)] or [[]]
    lotes[0] = lotes[0] + trabajos_k
    muestras, parar = [], threading.Event()
    th = threading.Thread(target=muestrear, args=(args.pid_servidor, parar, muestras, args.db), daemon=True)
    th.start()
    t0 = time.time()
    carpeta = tempfile.mkdtemp(prefix="carga-")
    procs = []
    for i, lote in enumerate(lotes):
        p = mp.Process(target=proceso, args=(args.url, lote, cuadros, args.duracion, fin, os.path.join(carpeta, f"{i}.json")))
        p.start()
        procs.append(p)
    for p in procs:
        p.join()
    parar.set()
    th.join(3)
    union = {"lat": {}, "cuenta": {}, "fallas": [], "fps": [], "integridad": []}
    for i in range(len(lotes)):
        ruta = os.path.join(carpeta, f"{i}.json")
        if not os.path.exists(ruta):
            union["fallas"].append(f"el proceso {i} del generador murió sin informe")
            continue
        d = json.load(open(ruta))
        for e, v in d["lat"].items():
            union["lat"].setdefault(e, []).extend(v)
        for c, n in d["cuenta"].items():
            union["cuenta"][c] = union["cuenta"].get(c, 0) + n
        union["fallas"] += d["fallas"]
        union["fps"] += d["fps"]
        union["integridad"] += d["integridad"]
    r = resumen(union, muestras, args, len(pacientes), len(plan["kines"]), time.time() - t0)
    r["muestras_servidor"] = muestras
    with open(args.salida, "w") as f:
        json.dump(r, f, indent=1, ensure_ascii=False)
    r.pop("muestras_servidor")
    lat = r.pop("latencias_ms")
    print(json.dumps(r, indent=1, ensure_ascii=False))
    print(f"{'endpoint':32}{'n':>7}{'p50':>9}{'p95':>9}{'p99':>9}{'max':>9}  (ms)")
    for e, v in sorted(lat.items()):
        print(f"{e:32}{v['n']:>7}{v['p50']:>9}{v['p95']:>9}{v['p99']:>9}{v['max']:>9}")


if __name__ == "__main__":
    main()
