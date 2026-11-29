# Publicar Kinemira con dominio y certificado (HU-31)

**Por qué hace falta.** La cámara del navegador solo funciona en un *contexto seguro*: `localhost` o una dirección con certificado.
En el equipo del box se veía bien; desde una casa, sin certificado, **no hay cámara**. Esto es lo que se necesita y cómo se
comprueba. El certificado y el dominio son trámites de calendario: conviene empezarlos antes.

## Lo que ya está hecho en el código

- `deploy/Caddyfile` + `deploy/docker-compose.prod.yml`: **Caddy** como proxy inverso. Pide el certificado a Let's Encrypt, **lo
  renueva solo** (una vez cada ~60 días) y lo guarda en el volumen `caddy_data`. El canal de la cámara (WebSocket) pasa por el
  mismo dominio sin configuración extra.
- La aplicación, con `FORZAR_HTTPS=true` y `PROXIES_CONFIABLES=1`, redirige a https, envía HSTS y marca las cookies `Secure`
  (comprobado en `tests/test_despliegue.py`). El compose las fija; no hay que ponerlas a mano.
- La aplicación no se publica: solo el proxy abre los puertos 80 y 443.

## Lo que falta hacer (y no depende del código)

1. **[PENDIENTE: dominio]** Un nombre (p. ej. `kinemira.hogardecristo.cl` o el que defina el cliente) con un registro A/AAAA que
   apunte al servidor. Sin él Let's Encrypt no puede emitir.
2. **[PENDIENTE: servidor]** Una máquina con Docker, con los puertos **80** y **443** abiertos hacia internet (el 80 lo usa
   Let's Encrypt para comprobar el dominio y para redirigir a https).
3. **[PENDIENTE: base de datos de producción]** Un proyecto de Supabase (o Postgres con PostgREST) con las migraciones de
   `supabase/migrations` aplicadas **sin el seed** (las cuentas del seed son solo de desarrollo). Crear el primer administrador
   a mano y entregarle su contraseña temporal.
4. El `.env` de producción (nunca en el repositorio):

   | Variable | Valor |
   |---|---|
   | `DOMINIO` | el dominio, sin `https://` |
   | `FLASK_SECRET_KEY` | `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
   | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY` | los de tu proyecto |
   | `SUPABASE_JWT_SECRET` | el secreto JWT del proyecto (≥ 32 caracteres); es tan sensible como la clave de servicio |
   | `URL_PUBLICA` | `https://<DOMINIO>` (el compose ya la fija; con ella los enlaces de acceso de las personas mayores salen bien y el canal queda atado al dominio) |

5. Si la base viene del prototipo (contraseñas en texto plano): `flask --app app migrar-contrasenas` y validar la restricción
   (`alter table "Usuarios" validate constraint usuarios_password_derivada`).

## Publicar

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file .env up -d --build
docker compose -f deploy/docker-compose.prod.yml logs -f caddy        # «certificate obtained successfully»
```

## Comprobar (criterios de HU-31)

1. **Certificado válido:** `curl -sSI https://<DOMINIO>/login | head -1` responde `HTTP/2 200` sin `-k`, y `curl -sSI http://<DOMINIO>`
   redirige a https. Además: `echo | openssl s_client -connect <DOMINIO>:443 -servername <DOMINIO> 2>/dev/null | openssl x509 -noout -dates -issuer`.
2. **Renovación automática:** `docker compose ... logs caddy | grep -i renew` y que el volumen `caddy_data` persista entre reinicios
   (`docker compose ... restart caddy` no pide un certificado nuevo).
3. **La cámara desde un equipo fuera de la red del box:** abrir `https://<DOMINIO>`, entrar como kinesiólogo → *Tiempo real*, y que
   el navegador pida el permiso de la cámara y cuente repeticiones.
4. **El canal de tiempo real sobre el mismo dominio:** en las herramientas del navegador (Red) debe verse `wss://<DOMINIO>/socket.io/`
   conectado; con `?medir=1` en la URL de la cámara se puede descargar la medición de la conexión (`docs/medicion_caudal.md`).
5. **Persona mayor:** generar un código en la ficha de un paciente y entrar con el enlace desde el teléfono o la tablet.

## Videos de los ejercicios: retención de 14 días y purga

El sistema guarda el video de cada ejercicio hecho con cámara **solo de quien el kinesiólogo marcó como «autoriza video»** y lo
borra solo a los 14 días. Qué hay que saber al publicar:

- **Bucket privado `grabaciones`:** lo crea la migración `20261128100000_grabaciones.sql` (privado, sin políticas, solo `video/webm` y
  `video/mp4`, hasta 50 MiB). Si la base de producción no trae Supabase Storage, hay que crear a mano un bucket privado con ese nombre.
  El navegador nunca recibe una URL del bucket: el video se sirve por rutas de la aplicación, que comprueban de quién es.
- **Variables (todas opcionales; estos son los valores por defecto):**

  | Variable | Valor | Qué hace |
  |---|---|---|
  | `GRABACIONES_ACTIVAS` | `true` | `false` apaga todo: no se emiten tickets ni se acepta lo que ya venía |
  | `GRABACIONES_DIAS` | `14` | días que se conserva un video (1 a 365); vence a `creado_en` + este plazo. **Cambiarlo solo afecta a los videos nuevos**: el vencimiento de cada video queda fijo al grabarlo (no se recalcula lo ya guardado) |
  | `GRABACIONES_MAX_MB` | `30` | tope por archivo (1 a 50, el máximo de Storage) |

- **Espacio:** unos 4,5 MB por minuto de video (un video típico de 70 s pesa ~5 MB); el plazo corto es lo que lo mantiene acotado. **La cuota es
  por archivo (30 MB), no por paciente:** a 14 días un paciente ocupa ~70 MB por cada «video por día» (6 al día ≈ 420 MB; 24 al día ≈ 1,7 GB).
  Conviene vigilar el espacio del bucket.
- **Proxy:** `deploy/Caddyfile` deja pasar cuerpos de hasta 53 MB **solo** en `/grabaciones/subir` (el resto de las rutas sigue en 3 MB). Si se pone otro proxy delante, hay que subir su tope de cuerpo para esa ruta: sin eso el video no llega (el ejercicio sigue igual, el navegador ignora el error). La app acota el cuerpo con `GRABACIONES_MAX_MB` antes de leerlo (y a 64 KB si quien sube no tiene sesión). Comprobado: `caddy validate` da *Valid configuration* y, con Caddy real y sin TLS, un video de 12 MB por `/grabaciones/subir` llega íntegro, mientras 4 MB a otra ruta y 54 MB a `/grabaciones/subir` se cortan con 413.
- **La purga.** Un video vencido **deja de servirse en el instante en que vence**, haya corrido la purga o no; la purga solo libera el
  espacio (borra el archivo y después su fila). Corre sola al subir y al listar videos, a lo más una vez por hora por proceso, pero
  **sin tráfico no corre**. Por eso hay que dejar un **cron diario en el servidor, y es un paso manual**: el compose de producción
  (`deploy/docker-compose.prod.yml`) no define ningún servicio que lo haga. Se ejecuta con `flask` dentro del contenedor del servicio `kinemira`
  y desde la carpeta del repositorio (donde está el `.env`).

  Primero, probar a mano (`--simular` solo **cuenta** lo vencido: no borra nada, imprime `Vencidas: N` y sale con 0):

  ```bash
  cd /ruta/a/kinemira
  docker compose -f deploy/docker-compose.prod.yml --env-file .env exec -T kinemira flask --app app purgar-grabaciones --simular
  ```

  Después, la línea de `crontab -e` lista para copiar (una vez al día, a las 03:30; cambiar solo `/ruta/a/kinemira`):

  ```cron
  30 3 * * * cd /ruta/a/kinemira && docker compose -f deploy/docker-compose.prod.yml --env-file .env exec -T kinemira flask --app app purgar-grabaciones >> /var/log/kinemira-purga.log 2>&1
  ```

  Informa `Borradas: N` y `Fallidas: M`. Una fallida (el almacén no respondió) conserva su fila y se reintenta en el pase siguiente;
  repetir el comando no hace daño. **Si hubo fallidas el comando sale con código 1** (con 0 fallidas, 0): un cron que envía correo
  cuando un trabajo falla avisará de que hay videos pasados de plazo. Cada fallida se cuenta una sola vez y no impide purgar las demás;
  tras 400 fallidas en una misma pasada el comando se corta (el almacén no responde). Sin Docker: `flask --app app purgar-grabaciones` con el mismo `.env`.
  **El primer video grabado no vence hasta pasados 14 días**, así que el cron no tendrá nada que borrar durante dos semanas: no hay que esperar
  a ese día para comprobarlo: `--simular` ya dice si el comando corre y llega a la base (no toca el almacén, así que no prueba el borrado).
- **Respaldos:** el bucket no forma parte del respaldo de la base y los videos no se respaldan aparte: se borran a los 14 días.
- **Antes de publicar el video (en orden):**
  1. Aplicar las **tres migraciones nuevas** a la base de producción, en orden y sin el seed: `20261128100000_grabaciones.sql` (tabla,
     bucket privado y políticas), `20261128110000_evaluacion_presencial.sql` (modo `presencial` de los registros) y
     `20261128120000_proteger_autorizacion_video.sql` (solo el kinesiólogo dueño cambia la autorización de video, también contra la API;
     sin ella el administrador podría hacerlo con su propio JWT). Son idempotentes y no tocan datos existentes.
  2. Programar el **cron** de `flask --app app purgar-grabaciones` (arriba) y comprobar que avisa: `--simular` cuenta sin borrar, y un código
     de salida distinto de 0 es la señal.
  3. Publicar con `docker compose -f deploy/docker-compose.prod.yml --env-file .env up -d --build` de modo que el proxy cargue el
     `Caddyfile` con la ruta `/grabaciones/subir` (53 MB); sin eso el video no llega.
  4. **En la demostración o la primera sesión real:** tras el último ejercicio, esperar unos **15 segundos** antes de pulsar «Ver cómo me fue».
     La última subida de video se pierde si la persona navega antes de que termine (límite conocido, abajo); el registro del ejercicio sí se guarda.
- **Límites que conviene conocer** (detalle y pruebas en `docs/seguridad_controles.md`, «Límites conocidos del video de los ejercicios»):
  - **El administrador llega a los videos restableciendo la clave de un kinesiólogo** (entra como él). Entregar la clave temporal al
    kinesiólogo **por otro medio** y que el administrador no la use.
  - **Una ficha borrada a mano en la base deja sus archivos huérfanos** en el bucket. Detectarlos:
    `select name from storage.objects o where bucket_id = 'grabaciones' and not exists (select 1 from public."Grabaciones" g where g.ruta = o.name);`
    (la carpeta es el id del paciente) y borrarlos con la API de Storage o Studio. Mejor: borrar los videos antes de borrar la ficha.
  - **La última subida se pierde** si la persona navega («Ver cómo me fue», cerrar la pestaña) antes de que termine, sobre todo con red lenta.
  - **Las sesiones supervisadas no graban.**
  - **No se probó en Safari/iPhone ni en Firefox** (solo Chromium): probar a mano antes de usarlo con pacientes.

## Respaldo y restauración

Con Supabase en la nube, el respaldo diario lo da el plan del proyecto; con Postgres propio, `pg_dump` programado y probar la
restauración al menos una vez. **[PENDIENTE: definir quién respalda, con qué frecuencia y cuánto se conserva (Ley 21.719).]**
