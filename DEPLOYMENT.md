# Despliegue de Kinemira (Docker Compose y GitHub Actions)

**Para instalar en un servidor, empezar por [INSTALACION.md](INSTALACION.md)** (`instalar.sh`: un solo comando, sin GitHub ni runner). Este
documento es el detalle técnico y el despliegue automático, que es opcional.

Estado: probado en un PC con Linux. **No se ha probado en el servidor de la UTA**, ni el runner, ni un certificado real.

## 1. Arquitectura

```
Internet ──80/443──► proxy (Caddy) ──► kinemira (Flask + MediaPipe) ──► pasarela ──► rest (PostgREST) ──► db (Postgres)
                                                                                └──► storage (videos) ──► db
                                                              migrate: corre una vez y aplica las migraciones pendientes
```

- Solo `proxy` publica puertos. La red `datos` es interna: la base, la API y el almacenamiento no salen a Internet.
- Datos persistentes (volúmenes): `db_data`, `storage_data`, `caddy_data`, `caddy_config`.
- **No es sin cortes (no hay zero-downtime):** un solo proceso guarda las sesiones de cámara en memoria. Cada actualización de la
  app interrumpe a quien esté haciendo ejercicios. Conviene desplegar fuera del horario de uso.

## 2. Archivos

| Ruta | Para qué |
|---|---|
| `Dockerfile`, `.dockerignore`, `docker-compose.yml` | Imagen y servicios |
| `.env.example` | Variables (desarrollo y servidor) |
| `deploy/generar-env.sh` | Crea el `.env` del servidor con secretos aleatorios |
| `deploy/desplegar.sh`, `respaldar.sh`, `restaurar.sh` | Actualizar, respaldar y reponer |
| `instalar.sh`, `INSTALACION.md` | Instalar o actualizar con un comando |
| `deploy/empaquetar.sh` | Paquete único con las imágenes, para instalar sin internet |
| `deploy/respaldo-diario.sh` | Lo que ejecuta el servicio `respaldos` |
| `deploy/crear-admin.sh` | Primer administrador |
| `deploy/Caddyfile`, `pasarela.Caddyfile`, `db/roles.sql`, `migrar.sh` | Configuración de los servicios |
| `deploy/probar-stack.sh`, `probar-despliegue.sh` | Pruebas (usan proyectos desechables) |
| `.github/workflows/ci.yml`, `deploy.yml` | Pruebas y despliegue |

En el servidor, `DEPLOY_PATH` (p. ej. `/opt/kinemira`) contiene `.env`, `app/`, `anterior/`, `respaldos/`, `version-actual` y `dc`.
`dc` es `docker compose` ya apuntando a la versión en marcha.

## 3. Probar en tu equipo

El `.env` de la raíz es el de **desarrollo**: no lo uses aquí. Crea uno aparte, fuera del repositorio.

```bash
deploy/generar-env.sh ~/kinemira-local.env localhost
sed -i 's/^PUERTO_HTTP=.*/PUERTO_HTTP=8080/; s/^PUERTO_HTTPS=.*/PUERTO_HTTPS=8443/; s|^URL_PUBLICA=.*|URL_PUBLICA=https://localhost:8443|' ~/kinemira-local.env
export ENV_FILE=~/kinemira-local.env
alias k='docker compose -p kinemira-local --env-file ~/kinemira-local.env'

k build                                   # construir
k up -d --wait                            # iniciar  ->  https://localhost:8443 (certificado local: el navegador avisa)
DC="docker compose -p kinemira-local --env-file $ENV_FILE" deploy/crear-admin.sh admin
k ps                                      # estado
k logs -f --tail 100 kinemira proxy       # logs
k down                                    # detener (los datos se conservan)
```

**Nunca uses `down -v`**: borra la base y los videos.

Pruebas automáticas: `deploy/probar-stack.sh` y `deploy/probar-despliegue.sh` (usan los puertos 55999, 58080 y 58443).

## 4. Qué pedir al administrador de la UTA

1. Docker Engine y Docker Compose v2 (2.20 o más nuevo), y `bash`, `curl`, `openssl`, `flock`, `git`.
2. Un usuario para el despliegue **en el grupo `docker`** y una carpeta propia (`/opt/kinemira`).
   Aviso: pertenecer al grupo `docker` equivale en la práctica a ser root; que el administrador lo sepa.
3. Puertos **80 y 443** entrantes, y el nombre de dominio con HTTPS.
4. **Salida** por el 443 hacia `github.com`, `*.githubusercontent.com`, `*.actions.githubusercontent.com`, `ghcr.io`,
   `public.ecr.aws` y Docker Hub. Si hay proxy institucional, hay que configurarlo en Docker y en el runner.
5. Que Docker y el servicio del runner arranquen solos al reiniciar el servidor.
6. Saber quién respalda y dónde (los respaldos quedan en el mismo servidor).

## 5. Preparar el servidor (una sola vez)

```bash
git clone https://github.com/dujuu/kinemira.git && cd kinemira       # repositorio privado: pide un token o una deploy key
mkdir -p /opt/kinemira
deploy/generar-env.sh /opt/kinemira/.env kinemira.EJEMPLO.cl          # nunca sobrescribe uno existente
```

Guarda una copia del `.env` fuera del servidor, en un lugar seguro.

### HTTPS: elegir un modo en el `.env`

| Caso | Qué poner |
|---|---|
| El certificado lo pide Caddy (Let's Encrypt; lo renueva solo). Requiere 80 y 443 abiertos a Internet y el DNS apuntando aquí | `PROXY_SITIO=kinemira.EJEMPLO.cl` |
| El HTTPS lo pone un proxy de la universidad delante | `PROXY_SITIO=:80` y `PROXY_REDES_CONFIABLES=<IP o red de ese proxy>` |
| La universidad entrega archivos de certificado para instalar aquí | Copiarlos a `/opt/kinemira/certificados/` como `sitio.crt` y `sitio.key`, y poner `PROXY_TLS=tls /certificados/sitio.crt /certificados/sitio.key` |
| Red interna sin dominio público | `PROXY_TLS=tls internal` (el navegador avisa) |

En el segundo caso el proxy de la universidad debe enviar `X-Forwarded-Proto: https`, permitir **WebSocket** y aceptar cuerpos de
hasta 53 MB en `/grabaciones/subir`. Si su IP no está en `PROXY_REDES_CONFIABLES`, la página entra en un bucle de redirecciones.
En todos los casos `URL_PUBLICA=https://<dominio>`.

En el primer caso, si el certificado todavía no se puede emitir, el despliegue falla en la comprobación final.

### Runner de GitHub

En GitHub: *Settings → Actions → Runners → New self-hosted runner → Linux*, y seguir los comandos que muestra (el token dura poco),
con la etiqueta `kinemira-prod`:

```bash
./config.sh --url https://github.com/dujuu/kinemira --token <TOKEN> --labels kinemira-prod
sudo ./svc.sh install <usuario> && sudo ./svc.sh start        # lo hace el administrador
```

**Riesgo que hay que aceptar a sabiendas:** cualquier persona con permiso de escritura en el repositorio puede subir una rama con un
workflow que use este runner y, como está en el grupo `docker`, actuar como root en el servidor y leer los datos de pacientes y el `.env`.
Da acceso de escritura solo a quien pueda tener ese poder. Si el repositorio se hace público, hay que quitar el runner.

## 6. Configurar GitHub

*Settings → Secrets and variables → Actions → **Variables***:

| Variable | Valor |
|---|---|
| `DEPLOY_PATH` | `/opt/kinemira` |
| `DEPLOY_ENABLED` | `true`, **solo cuando** el servidor, el `.env` y el runner estén listos |

**No hace falta ningún secreto**: la imagen se publica y se descarga con el `GITHUB_TOKEN` que GitHub crea en cada ejecución, y los
secretos de la aplicación viven solo en el `.env` del servidor. El workflow usa el entorno `produccion` (*Settings → Environments*;
ahí se puede exigir una aprobación manual si el plan de GitHub lo permite).

## 7. Primer despliegue

1. Comprobar §4 y §5.
2. Crear las variables de §6.
3. Subir `main`, o *Actions → Despliegue → Run workflow*.
4. En el servidor: `DC=/opt/kinemira/dc /opt/kinemira/app/deploy/crear-admin.sh admin` y entrar para cambiar la clave temporal.
5. Desde un equipo fuera de la universidad: abrir la página, iniciar sesión y probar la cámara.

El seed de desarrollo (`admin/admin123`) **no** se aplica en el servidor.

## 8. Cómo funciona el despliegue y las actualizaciones

Cada push a `main`: pruebas (`ci.yml`) → imagen `ghcr.io/dujuu/kinemira:<commit>` → `deploy/desplegar.sh` en el runner:

1. valida el `.env` y el compose; 2. descarga la imagen; 3. respalda la base; 4. copia los archivos nuevos;
5. aplica las migraciones pendientes (cada una en su transacción); 6. levanta, espera los healthchecks y pide `/login`.

Si algo falla, la versión anterior sigue o vuelve, y el workflow termina en error. Actualizar es simplemente hacer push a `main`.
Las pruebas tardan (en GitHub, entre 10 y 50 minutos según las últimas ejecuciones).

Las migraciones deben ser compatibles con la versión anterior de la app, porque **la vuelta atrás no deshace cambios en la base**.

## 9. Operar y recuperar

```bash
cd /opt/kinemira
./dc ps                                    # estado
./dc logs --tail 200 kinemira proxy        # logs (también: db, rest, storage)
./dc restart kinemira
./dc stop            # detener            ./dc up -d --no-build   # volver a levantar
DEPLOY_PATH=$PWD app/deploy/respaldar.sh                        # respaldo manual (se borran los de más de 14 días)
DEPLOY_PATH=$PWD app/deploy/restaurar.sh respaldos/<archivo>.dump
```

| Problema | Qué hacer |
|---|---|
| Una versión nueva no quedó sana | Ya volvió sola. Revisar el log del workflow, corregir y subir otra |
| Quedó sana pero con un error | `git revert` del cambio y push. Urgente: `DEPLOY_PATH=/opt/kinemira app/deploy/desplegar.sh <commit anterior>` desde `/opt/kinemira` |
| Una migración falló | No se aplicó nada de ese archivo y la app no se tocó. Corregir la migración y volver a subir |
| Se dañaron o borraron datos | `restaurar.sh` con el último respaldo bueno (reemplaza **todos** los datos; antes respalda lo actual). Los videos posteriores a ese respaldo quedan sin registro: la purga no los borra, ver la consulta de huérfanos en `docs/despliegue.md` |
| Se perdió el volumen de la base | Desplegar de nuevo (crea el esquema) y luego `restaurar.sh`. Los videos no se respaldan |

No cambies `POSTGRES_PASSWORD` con la base ya creada: los roles internos conservan la anterior. Para rotarla, primero
`alter user` de `postgres`, `supabase_admin`, `authenticator` y `supabase_storage_admin`, y después el `.env`.

## 10. Tareas diarias (automáticas)

No hace falta cron: las hacen dos servicios del compose.

- `tareas` borra los videos vencidos (14 días). Resultado: `./dc logs tareas`. Contar sin borrar:
  `./dc exec -T kinemira flask --app app purgar-grabaciones --simular`.
- `respaldos` guarda un respaldo diario de la base en `respaldos/` (además del que se hace en cada actualización). Si pasa más de un día
  sin respaldo, `./dc ps` lo muestra como `unhealthy`.

**Pendiente:** los respaldos quedan en el mismo disco que la base. Hay que acordar con la universidad dónde copiarlos fuera del
servidor; hasta entonces, un fallo del disco se lleva ambos.

## 11. Si solo hay acceso por SSH

El workflow **no** lo trae. Con los puertos 80 y 443 como únicos disponibles, GitHub no puede entrar por SSH, por eso se usa el runner.
Si más adelante se habilitara SSH, habría que cambiar el job `desplegar` y crear los secretos `SERVER_HOST`, `SERVER_USER`,
`SERVER_SSH_KEY`, `SERVER_PORT` y `DEPLOY_PATH`. Sin salida a Internet tampoco sirve
el runner: usar el paquete de `deploy/empaquetar.sh` (INSTALACION.md).
