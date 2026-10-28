"""Saca las capturas de los manuales (HU-35) de la aplicacion real, con datos de ejemplo que se borran al terminar.

Las imagenes salen de lo que la aplicacion muestra hoy: si una pantalla cambia, se vuelve a correr este script y el manual no
queda con una imagen vieja. Los datos son inventados a proposito («Paciente de ejemplo») y NUNCA de una persona real.

Requiere lo mismo que las pruebas de navegador: ``supabase start`` con las migraciones y el seed (usuarios ``kine`` y ``admin``),
el ``.env`` apuntando a esa base y ``pip install -r requirements-e2e.txt`` (usa el Chrome instalado).

    python scripts/capturar_manual.py                  # deja las imagenes en docs/manual/img/
    python scripts/capturar_manual.py --salida /ruta   # en otra carpeta
"""

import argparse
import os
import socket
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import httpx  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from supabase import create_client  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.repositories import Repositorio  # noqa: E402
from app.services import acceso_paciente  # noqa: E402

NOMBRE = "Paciente de ejemplo"
MARCA = "[ejemplo-manual]"           # va en las notas de la capsula: asi se reconoce lo creado por este script y se borra al final
ANCHO, ALTO = 1280, 800
KINE, CLAVE_KINE = "kine", "kine123"
ADMIN, CLAVE_ADMIN = "admin", "admin123"


def puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def levantar_servidor():
    puerto = puerto_libre()
    entorno = {k: v for k, v in os.environ.items() if k not in ("FLASK_SECRET_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
                                                                  "SUPABASE_ANON_KEY", "SUPABASE_JWT_SECRET", "PASSWORD_SCRYPT_N")}
    proceso = subprocess.Popen([sys.executable, "-m", "gunicorn", "--worker-class", "gthread", "--workers", "1", "--threads", "8",
                                "--bind", f"127.0.0.1:{puerto}", "app:app"], cwd=RAIZ, env=entorno,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    url = f"http://127.0.0.1:{puerto}"
    limite = time.monotonic() + 40
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{url}/login", timeout=1).status_code == 200:
                return proceso, url
        except httpx.HTTPError:
            time.sleep(0.3)
    proceso.terminate()
    raise SystemExit("El servidor no arranco: " + proceso.stderr.read().decode(errors="replace")[-1500:])


class Ejemplo:
    """Datos de ejemplo en la base local: un paciente con cápsula, tres semanas de actividad y una observacion."""

    def __init__(self, repo, ajustes, url):
        self.repo, self.ajustes, self.url, self.t = repo, ajustes, url, repo._tabla
        self.ids = {}

    def crear(self):
        t = self.t
        kine = t("Usuarios").select("id").eq("username", KINE).execute().data[0]["id"]
        ninguna = t("Limitaciones").select("id").eq("nombre", "Ninguna").execute().data[0]["id"]
        paciente = t("Pacientes").insert({"fk_id_kinesiologo": kine, "fk_id_limitacion": ninguna, "nombre_completo": NOMBRE,
                                          "fecha_nacimiento": "1948-03-02", "genero": "femenino", "peso": 62.5, "estatura": 1.55}).execute().data[0]
        nombres = ["Caminar con el talón", "Pararse de talón a puntas de los pies", "Sentarse y pararse"]
        ejercicios = {e["nombre"]: e["id"] for e in t("Ejercicios").select("id,nombre").in_("nombre", nombres).execute().data}
        faltan = [n for n in nombres if n not in ejercicios]
        if faltan:
            raise SystemExit(f"Faltan ejercicios en la biblioteca local (¿corrio el seed?): {faltan}")
        items = [{"fk_id_ejercicio": ejercicios[n], "series": 2, "cantidad": 8, "descanso_seg": 30, "nivel": None, "apoyo": None, "tobillera_kg": None}
                 for n in nombres]
        capsula = self.repo.guardar_capsula(None, kine, {"nombre": "Equilibrio en casa", "objetivo": "equilibrio",
                                                         "notas": f"Cápsula de ejemplo para el manual. {MARCA}", "items": items})
        hoy = date.today()
        asignacion = t("AsignacionesCapsula").insert({"fk_id_capsula": capsula, "fk_id_paciente": paciente["id_paciente"],
                                                      "fecha_inicio": (hoy - timedelta(days=24)).isoformat(),
                                                      "fecha_termino": (hoy + timedelta(days=30)).isoformat(), "frecuencia_semanal": 3}).execute().data[0]["id"]
        for atras in (22, 20, 17, 15, 13, 10, 8, 6, 3, 1):
            fin = (datetime.now(timezone.utc) - timedelta(days=atras, hours=2)).isoformat()
            t("Registros").insert({"fk_id_paciente": paciente["id_paciente"], "fk_id_ejercicio": ejercicios[nombres[2]], "fk_id_capsula": capsula,
                                   "fk_id_asignacion": asignacion, "medicion": "camara", "modo": "autoguiado", "repeticiones": 6 + (22 - atras) // 5,
                                   "finalizado_en": fin, "iniciado_en": fin}).execute()
        # Hoy hizo dos de los tres ejercicios, para que «Ver cómo me fue» muestre algo (el tercero queda pendiente).
        hechos = t("CapsulaEjercicios").select("id,fk_id_ejercicio,orden").eq("fk_id_capsula", capsula).order("orden").execute().data
        for item, medicion in ((hechos[0], "declarada"), (hechos[2], "camara")):
            for serie in (1, 2):
                fin = (datetime.now(timezone.utc) - timedelta(minutes=40 - 10 * serie)).isoformat()
                t("Registros").insert({"fk_id_paciente": paciente["id_paciente"], "fk_id_ejercicio": item["fk_id_ejercicio"], "fk_id_capsula": capsula,
                                       "fk_id_item_capsula": item["id"], "fk_id_asignacion": asignacion, "medicion": medicion, "modo": "autoguiado",
                                       "serie": serie, "repeticiones": 8 if medicion == "camara" else None, "repeticiones_objetivo": 8,
                                       "finalizado_en": fin, "iniciado_en": fin}).execute()
        t("Observaciones").insert({"fk_id_paciente": paciente["id_paciente"], "fk_id_usuario": kine, "fecha": hoy.isoformat(),
                                   "texto": "Camina con más seguridad y pide apoyo menos veces."}).execute()
        usuario = t("Usuarios").insert({"username": f"paciente-{paciente['id_paciente']}", "password": hash_password("no-se-usa-12345"), "rol": "Paciente",
                                        "nombre_completo": NOMBRE, "fk_id_paciente": paciente["id_paciente"]}).execute().data[0]["id"]
        codigo = acceso_paciente.generar_codigo()
        t("AccesosPaciente").insert({"fk_id_paciente": paciente["id_paciente"], "huella": acceso_paciente.huella(codigo, self.ajustes["FLASK_SECRET_KEY"]),
                                     "expira_en": (hoy + timedelta(days=30)).isoformat() + "T00:00:00+00:00"}).execute()
        self.ids = {"paciente": paciente["id_paciente"], "capsula": capsula, "usuario": usuario, "codigo": codigo}

    def borrar(self):
        t = self.t
        t("Pacientes").delete().eq("nombre_completo", NOMBRE).execute()          # cascada: registros, asignaciones, accesos, observaciones
        t("Capsulas").delete().like("notas", f"%{MARCA}%").execute()
        t("Usuarios").delete().like("username", "paciente-%").eq("nombre_completo", NOMBRE).execute()


def entrar(pagina, url, usuario, clave):
    pagina.goto(f"{url}/login")
    pagina.fill("[name=nombreUsuario]", usuario)
    pagina.fill("[name=password]", clave)
    with pagina.expect_navigation():
        pagina.click("[type=submit]")
    if "/login" in pagina.url:
        raise SystemExit(f"No se pudo entrar como {usuario}: {pagina.inner_text('body')[:200]}")


def foto(pagina, carpeta, nombre, completa=False, esperar=400):
    pagina.wait_for_timeout(esperar)
    pagina.evaluate("document.activeElement && document.activeElement.blur()")      # sin el recuadro de foco en el titulo
    pagina.screenshot(path=str(carpeta / f"{nombre}.png"), full_page=completa)
    print("  ", nombre)


def capturar(url, ejemplo, carpeta):
    pid, ids = ejemplo.ids["paciente"], ejemplo.ids
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel=os.environ.get("E2E_CANAL", "chrome") if os.environ.get("E2E_CANAL") != "chromium" else None,
                                      headless=True, args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        # ---- kinesiologo
        ctx = navegador.new_context(viewport={"width": ANCHO, "height": ALTO}, locale="es-CL")
        pg = ctx.new_page()
        pg.goto(f"{url}/login")
        foto(pg, carpeta, "k01_ingreso")
        entrar(pg, url, KINE, CLAVE_KINE)
        foto(pg, carpeta, "k02_inicio")
        pg.goto(f"{url}/pacientes")
        foto(pg, carpeta, "k03_pacientes")
        pg.goto(f"{url}/pacientes/nuevo")
        foto(pg, carpeta, "k04_paciente_nuevo", completa=True)
        pg.goto(f"{url}/paciente/{pid}")
        foto(pg, carpeta, "k05_ficha", completa=True)
        pg.goto(f"{url}/paciente/{pid}?pestana=programa")
        foto(pg, carpeta, "k06_programa", completa=True)
        pg.goto(f"{url}/paciente/{pid}?pestana=evolucion")
        foto(pg, carpeta, "k07_evolucion", completa=True)
        pg.goto(f"{url}/paciente/{pid}?pestana=historial")
        foto(pg, carpeta, "k08_historial", completa=True)
        pg.goto(f"{url}/capsulas")
        foto(pg, carpeta, "k09_capsulas")
        pg.goto(f"{url}/capsulas/nueva")
        foto(pg, carpeta, "k10_capsula_nueva", completa=True)
        pg.goto(f"{url}/perfil")
        foto(pg, carpeta, "k11_perfil")
        pg.close()
        ctx.close()
        # ---- administrador
        ctx = navegador.new_context(viewport={"width": ANCHO, "height": ALTO}, locale="es-CL")
        pg = ctx.new_page()
        entrar(pg, url, ADMIN, CLAVE_ADMIN)
        foto(pg, carpeta, "a01_inicio")
        pg.goto(f"{url}/usuarios")
        foto(pg, carpeta, "a02_usuarios")
        pg.goto(f"{url}/usuarios/nuevo")
        foto(pg, carpeta, "a03_usuario_nuevo", completa=True)
        pg.goto(f"{url}/listar_ejercicios")
        foto(pg, carpeta, "a04_ejercicios")
        pg.goto(f"{url}/auditoria")
        foto(pg, carpeta, "a05_auditoria")
        ctx.close()
        # ---- persona mayor (pantalla de tablet: es lo que usara en casa)
        ctx = navegador.new_context(viewport={"width": 900, "height": 1100}, locale="es-CL")
        pg = ctx.new_page()
        pg.goto(f"{url}/ingreso")
        foto(pg, carpeta, "p01_ingreso")
        pg.goto(f"{url}/ingreso/{ids['codigo']}")
        foto(pg, carpeta, "p02_confirmar")
        with pg.expect_navigation():
            pg.click("main button[type=submit], main input[type=submit]")
        foto(pg, carpeta, "p03_inicio")
        pg.goto(f"{url}/mi/sesion")
        foto(pg, carpeta, "p04_ejercicio", esperar=1200)
        pg.goto(f"{url}/mi/resumen")
        foto(pg, carpeta, "p05_resumen", completa=True)
        ctx.close()
        navegador.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=str(RAIZ / "docs" / "manual" / "img"))
    args = ap.parse_args()
    carpeta = Path(args.salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    ajustes = dotenv_values(RAIZ / ".env")
    repo = Repositorio(create_client(ajustes["SUPABASE_URL"], ajustes["SUPABASE_SERVICE_ROLE_KEY"]))
    ejemplo = Ejemplo(repo, ajustes, None)
    ejemplo.borrar()                       # por si una corrida anterior quedo a medias
    proceso, url = levantar_servidor()
    ejemplo.url = url
    try:
        ejemplo.crear()
        print(f"Capturando en {carpeta} ...")
        capturar(url, ejemplo, carpeta)
    finally:
        ejemplo.borrar()
        proceso.terminate()
        proceso.wait(timeout=10)
    print("Listo. Los datos de ejemplo se borraron.")


if __name__ == "__main__":
    main()
