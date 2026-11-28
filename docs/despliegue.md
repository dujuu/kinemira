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
  | `GRABACIONES_DIAS` | `14` | días que se conserva un video (1 a 365); vence a `creado_en` + este plazo |
  | `GRABACIONES_MAX_MB` | `30` | tope por archivo (1 a 50, el máximo de Storage) |

- **Espacio:** unos 4,5 MB por minuto de video; el plazo corto es lo que lo mantiene acotado.
- **Proxy:** `deploy/Caddyfile` deja pasar cuerpos de hasta 53 MB **solo** en `/grabaciones/subir` (el resto de las rutas sigue en 3 MB). Si se pone otro proxy delante, hay que subir su tope de cuerpo para esa ruta: sin eso el video no llega (el ejercicio sigue igual, el navegador ignora el error). La app acota el cuerpo con `GRABACIONES_MAX_MB` antes de leerlo.
- **La purga.** Un video vencido **deja de servirse en el instante en que vence**, haya corrido la purga o no; la purga solo libera el
  espacio (borra el archivo y después su fila). Corre sola al subir y al listar videos, a lo más una vez por hora por proceso, pero
  **sin tráfico no corre**: por eso hay un comando para un cron del servidor (diario basta):

  ```bash
  # contar lo vencido sin borrar nada
  docker compose -f deploy/docker-compose.prod.yml --env-file .env exec -T kinemira flask --app app purgar-grabaciones --simular
  # crontab del servidor: todos los días a las 03:30
  30 3 * * * cd /ruta/a/kinemira && docker compose -f deploy/docker-compose.prod.yml --env-file .env exec -T kinemira flask --app app purgar-grabaciones >> /var/log/kinemira-purga.log 2>&1
  ```

  Informa `Borradas: N` y `Fallidas: M`. Una fallida (el almacén no respondió) conserva su fila y se reintenta en el pase siguiente;
  repetir el comando no hace daño. Sin Docker: `flask --app app purgar-grabaciones` con el mismo `.env`.
- **Respaldos:** el bucket no forma parte del respaldo de la base y los videos no se respaldan aparte: se borran a los 14 días.

## Respaldo y restauración

Con Supabase en la nube, el respaldo diario lo da el plan del proyecto; con Postgres propio, `pg_dump` programado y probar la
restauración al menos una vez. **[PENDIENTE: definir quién respalda, con qué frecuencia y cuánto se conserva (Ley 21.719).]**
