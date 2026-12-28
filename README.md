# Kinemira

[![CI main](https://github.com/dujuu/kinemira/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dujuu/kinemira/actions/workflows/ci.yml?query=branch%3Amain)
[![CI desarrollo](https://github.com/dujuu/kinemira/actions/workflows/ci.yml/badge.svg?branch=proyecto4-hogar-de-cristo)](https://github.com/dujuu/kinemira/actions/workflows/ci.yml?query=branch%3Aproyecto4-hogar-de-cristo)

Aplicación web para el Programa Más Adultos Mayores Autovalentes (Hogar de Cristo): el kinesiólogo arma **cápsulas** de ejercicios
del Programa de Ejercicios de Otago, la persona mayor las hace en su casa guiada por su pantalla (con la cámara, por tiempo o
declarándolo) y el kinesiólogo ve su evolución y ajusta el plan. La cámara cuenta las repeticiones en el navegador y un motor de
visión (MediaPipe) las evalúa en el servidor.

`main` guarda el incremento entregado al cierre de cada sprint; el desarrollo diario va en `proyecto4-hogar-de-cristo`. El estado
original de 2023 queda en la etiqueta `entrega-2023`. Léase `TerminosYCondiciones.txt` para evitar cualquier uso indebido.

## Levantar el sistema en tu equipo (≈10 minutos)

**Necesitas:** Docker, [Supabase CLI](https://supabase.com/docs/guides/cli) y Python 3.12 (o solo Docker, si usas el contenedor).
La cámara es la del navegador (`localhost` cuenta como contexto seguro: no hace falta certificado en desarrollo).

```bash
git clone https://github.com/dujuu/kinemira.git && cd kinemira      # (el código está en GerontoApp-Modular/GerontoApp-Modular)
supabase start                       # base local (Postgres): aplica las migraciones de supabase/migrations y el seed
supabase status -o env               # muestra API_URL, ANON_KEY, SERVICE_ROLE_KEY y JWT_SECRET

cp .env.example .env                 # y completa FLASK_SECRET_KEY, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY y SUPABASE_JWT_SECRET
app/models/descargar_modelo.sh       # modelo de pose de MediaPipe (~5,6 MB; verifica su SHA-256)

# Opción A: en tu equipo
python -m venv venv && . venv/bin/activate && pip install -r requirements.txt
python app.py                        # http://127.0.0.1:5000

# Para instalar en un servidor: sudo ./instalar.sh <dominio> (ver INSTALACION.md)
# Opción B: todo en contenedores, con su propia base (usa un .env APARTE del de desarrollo; ver DEPLOYMENT.md §3)
deploy/generar-env.sh ~/kinemira-local.env localhost
export ENV_FILE=~/kinemira-local.env COMPOSE_ENV_FILES=~/kinemira-local.env
export COMPOSE_PROJECT_NAME=kinemira-local   # nombre propio: nunca pisa el de un servidor
docker compose up -d --build         # https://localhost (certificado local)
```

Cuentas de **desarrollo** que crea el seed (solo sirven en la base local): `admin` / `admin123` (administrador) y `kine` /
`kine123` (kinesiólogo). La persona mayor no tiene contraseña: el kinesiólogo le genera un código desde la ficha del paciente
(pestaña Programa → «Generar acceso»).

### Variables de entorno

Todas se validan al arrancar (`app/settings.py`): si falta una obligatoria o es débil, la aplicación no inicia y dice cuál.
Las obligatorias y las opcionales con su significado están comentadas en `.env.example`.

## Pruebas

```bash
pip install -r requirements-dev.txt
(cd front && npm ci && npm run build)   # las pantallas son Vue: las pruebas del servidor las dibujan con Node y los recorridos de navegador usan app/static/dist/
pytest -m "not vision and not e2e"   # ~1250 pruebas de la aplicación (con la base local arriba; sin ella se omiten las de integración)
node --test tests/js/*.test.js       # JavaScript sin navegador (también corre dentro de pytest; Node 26 no acepta la carpeta sola)
pytest -m vision                     # el motor sobre videos reales (~1 min)

# Contra Postgres real (RLS, funciones SQL, la app bajo las políticas): con `supabase start` y estas variables
eval "$(supabase status -o env | sed 's/^/export /')"
SUPABASE_TEST_SERVICE_KEY="$SERVICE_ROLE_KEY" SUPABASE_TEST_ANON_KEY="$ANON_KEY" SUPABASE_TEST_JWT_SECRET="$JWT_SECRET" \
SUPABASE_ANON_KEY="$ANON_KEY" pytest tests/test_seguridad.py tests/test_integracion_*.py

# Chrome real con cámara falsa (requiere ffmpeg): pip install -r requirements-e2e.txt
# Recorre cada pantalla de cada rol, «Atrás», enlaces compartidos, sesión caducada... (tests/e2e/test_flujos.py)
E2E=1 pytest tests/e2e
```

Cada envío pasa por estilo y seguridad (ruff, bandit, semgrep, gitleaks, pip-audit), pruebas, motor de visión con videos reales,
migraciones y políticas contra Postgres, construcción de la imagen y pruebas de navegador (`.github/workflows/ci.yml`).

## Cómo está armado

```
navegador ── HTTPS ──► Flask (blueprints) ──► formularios (WTForms) ──► servicios (reglas puras) ──► repositorios ──► Postgres (RLS)
   │                                                                                                      ▲
   └── WebSocket (cuadros JPEG) ──► socket_events ──► motor de visión (MediaPipe) ──► resultados ────────────┘
```

| Carpeta | Qué hay |
|---|---|
| `app/blueprints/` | Rutas delgadas, una por área (pacientes, rutinas, cápsulas, programa, seguimiento, persona mayor…) |
| `app/services/` | Reglas de negocio **puras** (sin Flask ni base): cápsulas, recorrido, evolución, progreso, compatibilidad… |
| `app/repositories/` | Acceso a datos por agregado; cada petición consulta con la identidad de quien la hace (ver `docs/seguridad_controles.md`) |
| `app/functions.py` | El motor de visión (conteo y calidad). **No se modifica** (ver `docs/decisiones_arquitectura.md`) |
| `app/static/js/` | JavaScript sin bibliotecas: transporte y adaptación de la cámara, voz, guía, máquina de la cápsula |
| `front/` | Todas las pantallas, como componentes Vue 3 (Vite): `cd front && npm ci && npm run build` genera `app/static/dist/`; Flask entrega los datos de cada una (`app/pagina.py`) |
| `supabase/migrations/` | Esquema, políticas de fila y funciones SQL (`supabase db reset` rehace todo) |
| `instalar.sh` | Instala todo en un servidor con Docker: `INSTALACION.md` |
| `deploy/` | Proxy, migraciones y scripts de despliegue: `DEPLOYMENT.md` |
| `tests/` | pytest, `tests/js` (node), `tests/e2e` (Chrome) |

## Documentación

| Documento | Para qué |
|---|---|
| `docs/decisiones_arquitectura.md` | Las decisiones de arquitectura y por qué se tomaron |
| `docs/canal_tiempo_real.md` | Los eventos del canal de la cámara: qué manda el navegador y qué devuelve el servidor |
| `docs/seguridad_controles.md` | Controles de seguridad (ISO/IEC 27001:2022 Anexo A y OWASP ASVS), dónde están y con qué prueba se comprueban |
| `DEPLOYMENT.md` | Desplegar, actualizar, respaldar y recuperar |
| `docs/despliegue.md` | Criterios de publicación (HU-31) y video |
| `docs/accesibilidad.md`, `docs/pauta_prueba_persona_mayor.md` | El estándar de la pantalla de la persona mayor y cómo probarla con personas reales |
| `docs/medicion_caudal.md` | Medición de la conexión y la adaptación para el domicilio (HU-28) |
| `docs/validacion_alertas.md` | Cómo validar las alertas de calidad con repeticiones mal hechas (HU-33) |
| `docs/registro_cambios.md` | Bitácora de cada cambio, con su verificación |
| `docs/trabajo_futuro.md` | Lo que queda fuera y por qué |
| `docs/calibracion_otago.md` | Qué ejercicios de Otago mide la cámara, sus parámetros (sin calibrar), qué no se mide y por qué, y cómo calibrar con personas |
| `docs/manual/` | Manuales de la persona mayor y del kinesiólogo (las capturas se regeneran con `scripts/capturar_manual.py`) |
| `docs/pruebas_usuarios/` | Protocolo de las pruebas con personas mayores y el kinesiólogo, y cómo resumir sus resultados (HU-34) |
| `docs/informe_final/` | Informe final y plantilla de la carta de aprobación del cliente |
