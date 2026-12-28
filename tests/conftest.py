"""Fixtures compartidas: Supabase se reemplaza por una base en memoria.

Cada test recibe un ``fake_db`` nuevo (sin estado compartido). La aplicacion
Flask es un singleton de modulo, asi que el fixture ``app`` guarda y restaura
todo lo que toca (configuracion, repositorio inyectado ).
"""

import os
import re
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

# Permite ``pytest`` desde cualquier directorio: la raiz del proyecto va al path.
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

# Configuracion de prueba: los tests no leen el .env real ni tocan Supabase.
os.environ.setdefault("FLASK_SECRET_KEY", "clave-de-prueba-no-usar-en-produccion-0123456789")
os.environ.setdefault("PASSWORD_SCRYPT_N", "1024")   # costo minimo: los tests hashean mucho (el real es 2^17; ver test_costo_scrypt)
os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
# HU-30: valores de relleno; las pruebas usan un repositorio falso, y las de integracion reciben los reales (SUPABASE_TEST_*).
os.environ.setdefault("SUPABASE_ANON_KEY", "anon-de-prueba-no-usar")
os.environ.setdefault("SUPABASE_JWT_SECRET", "prueba" * 7)
os.environ.setdefault(
    "SUPABASE_SERVICE_ROLE_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.prueba",
)

from app import app as flask_app  # noqa: E402
from app.auth import hash_password  # noqa: E402
from app.extensions import limiter  # noqa: E402
from app.repositories import Repositorio, set_repo  # noqa: E402
from app.services import almacen_video, grabaciones  # noqa: E402

# Ids y credenciales de los datos de prueba.
ADMIN, KINE_A, KINE_B, INACTIVO, LEGADO = 1, 2, 3, 4, 5
CLAVES = {
    "admin": "admin12345",
    "kinea": "kinea12345",
    "kineb": "kineb12345",
    "inactivo": "inactivo123",
    "legado": "legado123",
}
# scrypt es lento a proposito: se calcula una sola vez por sesion de tests.
_HASHES = {u: hash_password(c) for u, c in CLAVES.items() if u != "legado"}

PK = {"Pacientes": "id_paciente"}


def _coincide(fila, columna, patron):
    """ilike '%texto%' del esquema: ``busqueda`` es la columna generada (nombre + grupo, sin tildes)."""
    from app.utils.texto import normalizar
    if columna == "busqueda":
        valor = f"{fila.get('nombre') or ''} {fila.get('grupo_muscular') or ''}"
    else:
        valor = fila.get(columna) or ""
    return normalizar(patron.strip("%")) in normalizar(valor)


def _instante(valor):
    """datetime con zona si ``valor`` es un timestamp ISO con hora y zona; si no, None."""
    texto = valor.isoformat() if isinstance(valor, datetime) else str(valor)
    if len(texto) <= 10:                      # "2026-11-27": fecha sin hora
        return None
    try:
        instante = datetime.fromisoformat(texto)
    except ValueError:
        return None
    return instante if instante.tzinfo else None


def _comparables(a, b):
    """Par para comparar como lo hace Postgres: dos timestamptz se comparan como instantes
    (no como texto: mezclar +00:00 con -03:00 invierte el orden entre ~21:00 y 24:00 en Chile);
    cualquier otra cosa se sigue comparando como texto."""
    ia, ib = _instante(a), _instante(b)
    return (ia, ib) if ia and ib else (str(a), str(b))


class _Consulta:
    def __init__(self, db, tabla):
        self.db, self.tabla = db, tabla
        self.filtros, self.op, self.payload = [], "select", None
        self.rangos, self.ventana, self.contar, self.orden = [], None, False, []
        self.filtros_in = []
        self.filtros_not_in = []
        self.filtros_like = []
        self.filtros_neq = []
        self.filtros_nulos = []
        self.tope = None
        self._negar = False
        self.con_ejercicio = False
        self.con_capsula = False

    def select(self, *columnas, count=None):
        self.op, self.contar = "select", count == "exact"
        texto = " ".join(str(c) for c in columnas)
        self.con_ejercicio = "Ejercicios(" in texto     # uniones embebidas de PostgREST
        self.con_capsula = "Capsulas(" in texto
        return self

    def gte(self, k, v):
        self.rangos.append((k, "gte", v))
        return self

    def lte(self, k, v):
        self.rangos.append((k, "lte", v))
        return self

    def lt(self, k, v):
        self.rangos.append((k, "lt", v))
        return self

    def gt(self, k, v):
        self.rangos.append((k, "gt", v))
        return self

    def range(self, desde, hasta):
        self.ventana = (desde, hasta)
        return self

    def eq(self, k, v):
        self.filtros.append((k, v))
        return self

    def or_(self, _expr):
        return self

    def neq(self, k, v):
        self.filtros_neq.append((k, v))
        return self

    def is_(self, k, valor):
        """``is.null`` de PostgREST."""
        self.filtros_nulos.append(k)
        return self

    def ilike(self, k, patron):
        self.filtros_like.append((k, patron))
        return self

    def in_(self, k, valores):
        (self.filtros_not_in if self._negar else self.filtros_in).append((k, list(valores)))
        self._negar = False
        return self

    @property
    def not_(self):
        """``not.`` de PostgREST: solo se sabe negar ``in_`` (lo unico que usa la aplicacion)."""
        self._negar = True
        return self

    def limit(self, n):
        self.tope = n
        return self

    def order(self, k, desc=False, **_kw):
        self.orden.append((k, desc))
        return self

    def insert(self, fila, **_kw):
        self.op, self.payload = "insert", fila
        return self

    def update(self, cambios):
        self.op, self.payload = "update", cambios
        return self

    def delete(self):
        self.op = "delete"
        return self

    def execute(self):
        filas = self.db.setdefault(self.tabla, [])
        sel = [f for f in filas if all(f.get(k) == v for k, v in self.filtros)
               and all(f.get(k) in vs for k, vs in self.filtros_in)
               and all(f.get(k) not in vs for k, vs in self.filtros_not_in)
               and all(_coincide(f, k, p) for k, p in self.filtros_like)
               and all(f.get(k) != v for k, v in self.filtros_neq)
               and all(f.get(k) is None for k in self.filtros_nulos)]
        pk = PK.get(self.tabla, "id")
        if self.op == "insert":
            nueva = dict(self.payload)
            nueva[pk] = max([f.get(pk, 0) for f in filas] or [0]) + 1
            if self.tabla == "Usuarios":
                nueva.setdefault("activo", True)
                nueva.setdefault("debe_cambiar_password", False)
                nueva.setdefault("creado_en", "2026-10-03T12:00:00+00:00")
                nueva.setdefault("ultimo_acceso", None)
            if self.tabla == "Pacientes":
                nueva.setdefault("activo", True)
                nueva.setdefault("autoriza_video", False)         # not null default false
                nueva.setdefault("autoriza_video_en", None)
            if self.tabla == "Grabaciones":
                if any(f.get("sesion_camara") == nueva.get("sesion_camara") or f.get("ruta") == nueva.get("ruta") for f in filas):
                    raise Exception("23505 duplicate key value violates unique constraint on Grabaciones")    # indices unicos
                nueva.setdefault("creado_en", datetime.now(timezone.utc).isoformat())
            if self.tabla == "AccesosPaciente":
                nueva.setdefault("revocado_en", None)
                nueva.setdefault("ultimo_uso", None)
                nueva.setdefault("creado_en", datetime.now(timezone.utc).isoformat())
            if self.tabla == "Auditoria":  # default now() de la columna
                nueva.setdefault("ocurrido_en", datetime.now(timezone.utc).isoformat())
            filas.append(nueva)
            return SimpleNamespace(data=[dict(nueva)])
        if self.op == "update":
            for f in sel:
                f.update(self.payload)
            return SimpleNamespace(data=[dict(f) for f in sel])
        if self.op == "delete":
            if self.tabla == "Capsulas" and any(a["fk_id_capsula"] in {f["id"] for f in sel}
                                                for a in self.db.get("AsignacionesCapsula", [])):
                raise Exception("23503 update or delete on table Capsulas violates foreign key constraint")
            for f in sel:
                filas.remove(f)
                if self.tabla == "Pacientes":
                    ids_rutinas = {r["id"] for r in self.db.get("Rutinas", []) if r.get("fk_id_paciente") == f[pk]}
                    for hija in ("Sesiones", "Rutinas", "Registros", "AsignacionesCapsula", "Grabaciones"):
                        self.db[hija] = [h for h in self.db.get(hija, []) if h.get("fk_id_paciente") != f[pk]]
                    self._borrar_items(ids_rutinas)
                if self.tabla == "Rutinas":
                    self._borrar_items({f["id"]})
                if self.tabla == "Capsulas":
                    self.db["CapsulaEjercicios"] = [i for i in self.db.get("CapsulaEjercicios", [])
                                                    if i.get("fk_id_capsula") != f["id"]]
            return SimpleNamespace(data=[dict(f) for f in sel])
        for k, op, v in self.rangos:
            comparar = {"gte": lambda a, b: a >= b, "lte": lambda a, b: a <= b, "lt": lambda a, b: a < b,
                        "gt": lambda a, b: a > b}[op]
            sel = [f for f in sel if f.get(k) is not None and comparar(*_comparables(f.get(k), v))]
        total = len(sel)
        for k, desc in reversed(self.orden):
            sel = sorted(sel, key=lambda f: (f.get(k) is None, f.get(k) if f.get(k) is not None else 0), reverse=desc)
        if self.ventana:
            sel = sel[self.ventana[0]:self.ventana[1] + 1]
        if self.tope is not None:
            sel = sel[:self.tope]
        datos = [dict(f) for f in sel]
        if self.con_ejercicio:
            catalogo = {e["id"]: e for e in self.db.get("Ejercicios", [])}
            for d in datos:
                e = catalogo.get(d.get("fk_id_ejercicio"))
                d["Ejercicios"] = {"nombre": e.get("nombre"), "tipo": e.get("tipo"), "unidad_dosis": e.get("unidad_dosis")} if e else None
        if self.con_capsula:
            capsulas = {c["id"]: c for c in self.db.get("Capsulas", [])}
            for d in datos:
                c = capsulas.get(d.get("fk_id_capsula"))
                d["Capsulas"] = {"nombre": c.get("nombre"), "objetivo": c.get("objetivo")} if c else None
        return SimpleNamespace(data=datos, count=total if self.contar else None)


def _borrar_items(self, ids_rutinas):
    """on delete cascade de RutinaEjercicios al borrar rutinas."""
    self.db["RutinaEjercicios"] = [i for i in self.db.get("RutinaEjercicios", [])
                                   if i.get("fk_id_rutina") not in ids_rutinas]


_Consulta._borrar_items = _borrar_items


class _FakeBucket:
    """``client.storage.from_(bucket)`` de supabase-py: subir (con ``upsert``), bajar y borrar archivos de un bucket."""

    def __init__(self, archivos):
        self._archivos = archivos

    def upload(self, ruta, archivo, file_options=None):
        opciones = dict(file_options or {})
        if ruta in self._archivos and str(opciones.get("upsert", "false")).lower() != "true":
            raise Exception("Duplicate: The resource already exists")
        self._archivos[ruta] = {"datos": bytes(archivo), "tipo": opciones.get("content-type")}
        return SimpleNamespace(path=ruta)

    def download(self, ruta):
        if ruta not in self._archivos:
            raise Exception("Object not found")
        return self._archivos[ruta]["datos"]

    def remove(self, rutas):
        return [{"name": r} for r in rutas if self._archivos.pop(r, None) is not None]       # lo que no estaba no es un error


class FakeStorage:
    """``client.storage``: buckets en memoria (``archivos(bucket)`` -> ``{ruta: {"datos", "tipo"}}`` para mirar lo guardado)."""

    def __init__(self):
        self._buckets = {}

    def list_buckets(self):
        return []

    def from_(self, bucket):
        return _FakeBucket(self.archivos(bucket))

    def archivos(self, bucket):
        return self._buckets.setdefault(bucket, {})


class FakeAlmacen:
    """``AlmacenVideo`` en memoria para las pruebas de las rutas y de la purga (no toca el disco ni la red).

    ``archivos``: ``{ruta: (bytes, mime)}``. ``fallar``: operaciones que lanzan (``{"subir", "bajar", "borrar"}``);
    ``fallar_borrado``: rutas cuyo borrado lanza (para fallar solo con un archivo). ``borrados``: las rutas que se borraron."""

    ruta_de = staticmethod(almacen_video.ruta_de)

    def __init__(self):
        self.archivos, self.fallar, self.fallar_borrado, self.borrados = {}, set(), set(), []

    def subir(self, ruta, datos, mime):
        if "subir" in self.fallar:
            raise RuntimeError("almacen caido")
        if ruta in self.archivos:                 # como el almacen de verdad: se sube sin upsert, nunca se pisa lo que ya esta
            raise almacen_video.YaExiste(ruta)
        self.archivos[ruta] = (bytes(datos), almacen_video.normalizar_mime(mime))

    def bajar(self, ruta):
        if "bajar" in self.fallar:
            raise RuntimeError("almacen caido")
        if ruta not in self.archivos:             # el almacen responde pero el archivo no esta (como el 404 «Object not found» de verdad)
            raise almacen_video.ArchivoAusente(ruta)
        return self.archivos[ruta][0]

    def borrar(self, ruta):
        if "borrar" in self.fallar or ruta in self.fallar_borrado:
            raise RuntimeError("almacen caido")
        self.borrados.append(ruta)
        self.archivos.pop(ruta, None)             # como el almacen de verdad: borrar lo que ya no esta no es un error


class FakeSupabase:
    """Cliente supabase minimo en memoria (tablas = listas de dicts).

    Emula el ``on delete cascade`` del esquema: borrar un paciente borra sus
    filas de Sesiones y Rutinas (supabase/migrations/20260707000000_init_schema.sql).
    """

    def __init__(self):
        base = {"creado_en": "2026-03-12T10:00:00+00:00", "ultimo_acceso": None,
                "activo": True, "debe_cambiar_password": False}
        self.db = {
            "Usuarios": [
                {**base, "id": ADMIN, "username": "admin", "password": _HASHES["admin"],
                 "rol": "Administrador", "nombre_completo": "Ana Admin"},
                {**base, "id": KINE_A, "username": "kinea", "password": _HASHES["kinea"],
                 "rol": "Kinesiologo", "nombre_completo": "Kiko A"},
                {**base, "id": KINE_B, "username": "kineb", "password": _HASHES["kineb"],
                 "rol": "Kinesiologo", "nombre_completo": "Beto B"},
                {**base, "id": INACTIVO, "username": "inactivo", "password": _HASHES["inactivo"],
                 "rol": "Kinesiologo", "nombre_completo": "Ines Inactiva", "activo": False},
                # Cuenta legada: contrasena en texto plano.
                {**base, "id": LEGADO, "username": "legado", "password": CLAVES["legado"],
                 "rol": "Kinesiologo", "nombre_completo": "Lola Legado"},
            ],
            "Limitaciones": [
                {"id": 1, "nombre": "Ninguna", "descripcion": "Sin limitación física registrada.", "activa": True},
                {"id": 7, "nombre": "Silla de ruedas", "descripcion": "Se desplaza en silla de ruedas.", "activa": True},
                {"id": 8, "nombre": "Antigua", "descripcion": "", "activa": False},
            ],
            "Pacientes": [
                {"id_paciente": 1, "fk_id_kinesiologo": KINE_A, "fk_id_limitacion": 7,
                 "fecha_nacimiento": "1948-03-14", "nombre_completo": "María González", "activo": True,
                 "genero": "femenino", "peso": 62.5, "estatura": 1.55},
                {"id_paciente": 2, "fk_id_kinesiologo": KINE_A, "fk_id_limitacion": 1,
                 "fecha_nacimiento": "1950-01-01", "nombre_completo": "José Pérez", "activo": True,
                 "genero": "masculino", "peso": None, "estatura": None},
                {"id_paciente": 3, "fk_id_kinesiologo": KINE_B, "fk_id_limitacion": 1,
                 "fecha_nacimiento": "1945-05-05", "nombre_completo": "Pedro Ajeno", "activo": True,
                 "genero": "masculino", "peso": 70, "estatura": 1.7},
            ],
            "Sesiones": [
                {"id": 1, "fk_id_paciente": 1, "fecha": "2026-09-28", "objetivo": "Equilibrio",
                 "evaluacion": "No logrado", "comentarios": "c"},
                {"id": 2, "fk_id_paciente": 3, "fecha": "2026-09-01", "objetivo": "Ajena",
                 "evaluacion": "No logrado", "comentarios": ""},
            ],
            "Rutinas": [
                {"id": 1, "fk_id_paciente": 1, "titulo": "RutinaDeMaria", "objetivo": "salud",
                 "duracion": 30, "notas": "n"},
                {"id": 2, "fk_id_paciente": 3, "titulo": "RutinaAjenaXYZ", "objetivo": "fuerza",
                 "duracion": 20, "notas": ""},
                {"id": 3, "fk_id_paciente": 2, "titulo": "RutinaDeJose", "objetivo": "flexibilidad",
                 "duracion": 15, "notas": ""},
            ],
            # Rutina 1 (de kinea) tiene el mismo ejercicio dos veces; la rutina 2 es de kineb.
            "RutinaEjercicios": [
                {"id": 1, "fk_id_rutina": 1, "fk_id_ejercicio": 9, "orden": 10},
                {"id": 2, "fk_id_rutina": 1, "fk_id_ejercicio": 9, "orden": 20},
                {"id": 3, "fk_id_rutina": 2, "fk_id_ejercicio": 9, "orden": 10},
            ],
            "Capsulas": [
                {"id": 1, "fk_id_usuario": KINE_A, "nombre": "CapsulaDeKinea", "objetivo": "salud", "notas": None,
                 "modificado_en": "2026-10-01T10:00:00+00:00"},
            ],
            "CapsulaEjercicios": [
                {"id": 1, "fk_id_capsula": 1, "fk_id_ejercicio": 9, "orden": 10, "series": 1, "cantidad": 10,
                 "descanso_seg": 0, "nivel": None, "apoyo": None, "tobillera_kg": None},
            ],
            "Ejercicios": [
                {"id": 9, "nombre": "Sentadilla", "tipo": "fortalecimiento", "unidad_dosis": "repeticiones",
                 "cantidad_base": 10, "por_lado": False, "usa_tobillera": False,
                 "grupo_muscular": "piernas", "descripcion": "d", "equipamiento": "ninguno",
                 "link_video": "", "fk_id_usuario": 1, "tipo_evaluacion": None},
            ],
        }
        self.storage = FakeStorage()

    def table(self, nombre):
        return _Consulta(self.db, nombre)

    def rpc(self, nombre, params):
        """Emula las funciones SQL de capsulas (la prueba contra Postgres real esta en
        tests/test_integracion_capsulas.py): todo o nada, y la capsula ajena no se toca."""
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=_FUNCIONES_SQL[nombre](self, params)))

    def rows(self, tabla):
        return self.db.setdefault(tabla, [])

    def usuario(self, username):
        return next((u for u in self.db["Usuarios"] if u["username"] == username), None)


def _guardar_capsula(fake, p):
    items = p["p_items"]
    if not items or len(items) > 30:
        raise Exception("22023 La cápsula necesita entre 1 y 30 ejercicios")
    for i in items:   # restricciones de la tabla CapsulaEjercicios (segunda barrera)
        if not (1 <= i["series"] <= 10 and 1 <= i["cantidad"] <= 999 and 0 <= (i.get("descanso_seg") or 0) <= 600):
            raise Exception("23514 check constraint")
    capsulas = fake.db.setdefault("Capsulas", [])
    if p["p_id"] is None:
        cap = {"id": max([c["id"] for c in capsulas] or [0]) + 1, "fk_id_usuario": p["p_usuario"],
               "modificado_en": "2026-10-23T12:00:00+00:00"}
        capsulas.append(cap)
    else:
        cap = next((c for c in capsulas if c["id"] == p["p_id"] and c["fk_id_usuario"] == p["p_usuario"]), None)
        if cap is None:
            raise Exception("P0002 Cápsula no encontrada")
    cap.update(nombre=p["p_nombre"].strip(), objetivo=p["p_objetivo"], notas=p["p_notas"])
    # Como la funcion SQL: cada ejercicio nuevo toma al primer existente del mismo ejercicio de la biblioteca (conserva su id).
    todas = fake.db.setdefault("CapsulaEjercicios", [])
    sin_reclamar = sorted([f for f in todas if f["fk_id_capsula"] == cap["id"]], key=lambda f: (f["orden"], f["id"]))
    resto = [f for f in todas if f["fk_id_capsula"] != cap["id"]]
    base = max([f["id"] for f in todas] or [0])
    nuevas = []
    for n, i in enumerate(items, start=1):
        previa = next((f for f in sin_reclamar if f["fk_id_ejercicio"] == i["fk_id_ejercicio"]), None)
        if previa is not None:
            sin_reclamar.remove(previa)
            nuevas.append({**previa, "orden": n * 10, **i})
        else:
            base += 1
            nuevas.append({"id": base, "fk_id_capsula": cap["id"], "orden": n * 10, **i})
    fake.db["CapsulaEjercicios"] = resto + nuevas
    return cap["id"]


def _duplicar_capsula(fake, p):
    capsulas = fake.db.setdefault("Capsulas", [])
    orig = next((c for c in capsulas if c["id"] == p["p_id"] and c["fk_id_usuario"] == p["p_usuario"]), None)
    if orig is None:
        raise Exception("P0002 Cápsula no encontrada")
    nueva = {**orig, "id": max(c["id"] for c in capsulas) + 1, "nombre": p["p_nombre"] or f"{orig['nombre']} (copia)"}
    capsulas.append(nueva)
    items = fake.db.setdefault("CapsulaEjercicios", [])
    base = max([f["id"] for f in items] or [0])
    items += [{**f, "id": base + n, "fk_id_capsula": nueva["id"]}
              for n, f in enumerate([f for f in items if f["fk_id_capsula"] == orig["id"]], start=1)]
    return nueva["id"]


def _ajustar_plan(fake, p):
    """Emula public.ajustar_plan: copia la capsula, cierra la asignacion vieja hoy y asigna la copia desde manana."""
    from datetime import date, timedelta
    asignaciones = fake.db.setdefault("AsignacionesCapsula", [])
    hoy = date.fromisoformat(p["p_hoy"])
    a = next((x for x in asignaciones if x["id"] == p["p_asignacion"]), None)
    if a is None or not (date.fromisoformat(str(a["fecha_inicio"])) <= hoy <= date.fromisoformat(str(a["fecha_termino"]))):
        raise Exception("P0002 La asignación no está vigente")
    nueva_capsula = _duplicar_capsula(fake, {"p_id": a["fk_id_capsula"], "p_usuario": p["p_usuario"], "p_nombre": p["p_nombre"]})
    inicio = hoy + timedelta(days=1)
    termino = max(date.fromisoformat(str(a["fecha_termino"])), inicio + timedelta(days=6))
    a["fecha_termino"] = hoy.isoformat()
    nueva = {"id": max(x["id"] for x in asignaciones) + 1, "fk_id_capsula": nueva_capsula, "fk_id_paciente": a["fk_id_paciente"],
             "fecha_inicio": inicio.isoformat(), "fecha_termino": termino.isoformat(), "frecuencia_semanal": a["frecuencia_semanal"],
             "creado_por": p["p_usuario"]}
    asignaciones.append(nueva)
    return {"id_capsula": nueva_capsula, "id_asignacion": nueva["id"]}


def _definir_incompatibilidades(fake, p):
    """Emula public.definir_incompatibilidades: reemplaza todo lo marcado para el ejercicio."""
    filas = [f for f in fake.db.setdefault("EjercicioIncompatibilidades", []) if f["fk_id_ejercicio"] != p["p_ejercicio"]]
    filas += [{"fk_id_ejercicio": p["p_ejercicio"], "fk_id_limitacion": i["fk_id_limitacion"], "motivo": i["motivo"],
               "definido_por": p["p_usuario"]} for i in p["p_items"]]
    fake.db["EjercicioIncompatibilidades"] = filas
    return len(p["p_items"])


def _ultima_actividad_de(fake, p):
    """Emula public.ultima_actividad_de: el instante mas reciente de Registros por paciente."""
    ultimas = {}
    for r in fake.db.setdefault("Registros", []):
        if r.get("fk_id_paciente") in p["p_ids"] and not r.get("anulada_en"):
            instante = r.get("finalizado_en") or r.get("iniciado_en")
            if instante and instante > ultimas.get(r["fk_id_paciente"], ""):
                ultimas[r["fk_id_paciente"]] = instante
    return [{"fk_id_paciente": k, "ultima": v} for k, v in ultimas.items()]


_FUNCIONES_SQL = {"ultima_actividad_de": _ultima_actividad_de, "guardar_capsula": _guardar_capsula, "duplicar_capsula": _duplicar_capsula, "ajustar_plan": _ajustar_plan,
                  "definir_incompatibilidades": _definir_incompatibilidades}


def crear_usuario(fake_db, username, password=None, rol="Kinesiologo", nombre="Usuario Prueba",
                  activo=True, legado=False, debe_cambiar_password=False):
    """Inserta un usuario; ``legado=True`` guarda la contrasena en texto plano."""
    password = password or "clave12345"
    fila = {
        "id": max(u["id"] for u in fake_db.db["Usuarios"]) + 1,
        "username": username, "password": password if legado else hash_password(password),
        "rol": rol, "nombre_completo": nombre, "activo": activo,
        "debe_cambiar_password": debe_cambiar_password,
        "creado_en": "2026-03-12T10:00:00+00:00", "ultimo_acceso": None,
    }
    fake_db.db["Usuarios"].append(fila)
    return fila


def login(client, username, password, **extra):
    """POST /login sin seguir redirecciones; devuelve la respuesta."""
    datos = {"nombreUsuario": username, "password": password}
    datos.update(extra)
    return client.post("/login", data=datos)


@pytest.fixture
def fake_db():
    return FakeSupabase()


@pytest.fixture(autouse=True)
def almacen_fake():
    """El almacen de videos de la aplicacion es un ``FakeAlmacen`` en TODA prueba (ninguna llega a Storage de verdad); la
    prueba que quiera mirar o romper el almacen pide este fixture. Tambien olvida cuando corrio la ultima purga."""
    fake = FakeAlmacen()
    almacen_video.set_almacen(fake)
    grabaciones.reiniciar_purga()
    try:
        yield fake
    finally:
        almacen_video.set_almacen(None)
        grabaciones.reiniciar_purga()


def _configurar_app(fake_db, monkeypatch, csrf):
    anterior = {k: flask_app.config.get(k) for k in ("TESTING", "WTF_CSRF_ENABLED", "PROPAGATE_EXCEPTIONS")}
    secreto = flask_app.secret_key
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=csrf)
    limiter.enabled = False
    flask_app.secret_key = "clave-de-prueba-no-usar-en-produccion"
    set_repo(Repositorio(fake_db))
    try:
        yield flask_app
    finally:
        set_repo(None)
        flask_app.secret_key = secreto
        flask_app.config.update(anterior)


@pytest.fixture
def app(fake_db, monkeypatch):
    yield from _configurar_app(fake_db, monkeypatch, csrf=False)


@pytest.fixture
def app_csrf(fake_db, monkeypatch):
    """Misma app con la proteccion CSRF activa (solo para tests/test_csrf.py)."""
    yield from _configurar_app(fake_db, monkeypatch, csrf=True)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def client_csrf(app_csrf):
    return app_csrf.test_client()


@pytest.fixture(autouse=True)
def _pantallas_vue_dibujadas(request):
    """Las respuestas de los clientes de pruebas traen la pantalla Vue dibujada (tests/ssr.py), no solo el cascarón."""
    from app import app as flask_app
    from tests.ssr import ClienteConPantallas
    if "app" in request.fixturenames or "app_csrf" in request.fixturenames:
        flask_app.test_client_class = ClienteConPantallas
    yield


CODIGO_PACIENTE = "ABCDEFGHJK"      # codigo de acceso de la persona mayor del paciente 1 (María González)
PACIENTE_USUARIO = 6


def dar_acceso_al_paciente(fake_db, id_paciente=1, codigo=CODIGO_PACIENTE, id_usuario=PACIENTE_USUARIO, **cambios):
    """Crea la cuenta de la persona mayor y un codigo de acceso vigente en la base falsa (la huella usa el secreto
    en vigor, por eso se llama dentro de la prueba)."""
    from datetime import datetime, timedelta, timezone

    from app.services import acceso_paciente
    paciente = next(p for p in fake_db.rows("Pacientes") if p["id_paciente"] == id_paciente)
    if not any(u["id"] == id_usuario for u in fake_db.rows("Usuarios")):
        fake_db.rows("Usuarios").append({
            "id": id_usuario, "username": f"paciente-{id_paciente}", "password": "no-se-usa", "rol": "Paciente",
            "nombre_completo": paciente["nombre_completo"], "activo": True, "debe_cambiar_password": False,
            "creado_en": "2026-10-01T10:00:00+00:00", "ultimo_acceso": None, "fk_id_paciente": id_paciente})
    ahora = datetime.now(timezone.utc)
    acceso = {"id": len(fake_db.rows("AccesosPaciente")) + 1, "fk_id_paciente": id_paciente,
              "huella": acceso_paciente.huella(codigo, flask_app.secret_key), "creado_por": KINE_A,
              "creado_en": (ahora - timedelta(days=1)).isoformat(), "expira_en": (ahora + timedelta(days=100)).isoformat(),
              "revocado_en": None, "ultimo_uso": None, **cambios}
    fake_db.rows("AccesosPaciente").append(acceso)
    return acceso


@pytest.fixture
def login_as(app, fake_db):
    """Fabrica de clientes ya autenticados: ``login_as('kinea')``; ``login_as('paciente')`` entra con su codigo."""
    def _login(username):
        c = app.test_client()
        if username == "paciente":
            dar_acceso_al_paciente(fake_db)
            r = c.post("/ingreso", data={"codigo": CODIGO_PACIENTE})
        else:
            r = login(c, username, CLAVES[username])
        assert r.status_code == 302, (username, r.status_code)
        return c
    return _login


@pytest.fixture
def kine_a(login_as):
    return login_as("kinea")


@pytest.fixture
def kine_b(login_as):
    return login_as("kineb")


@pytest.fixture
def admin(login_as):
    return login_as("admin")


def texto(respuesta):
    return respuesta.get_data(as_text=True)


def datos_de_pagina(respuesta):
    """Los datos que el servidor entregó a una pantalla Vue: ``{"componente", "layout", "props", "global"}``."""
    import json
    m = re.search(r'<script type="application/json" id="datos-pagina">(.*?)</script>', respuesta.get_data(as_text=True), re.S)
    assert m, "la respuesta no es una pantalla Vue"
    return json.loads(m.group(1))


@pytest.fixture
def con_limite(app):
    """Activa Flask-Limiter (apagado en el resto de los tests) y limpia contadores."""
    from app.extensions import limiter
    limiter.enabled = True
    limiter.reset()
    yield app
    limiter.reset()
    limiter.enabled = False
