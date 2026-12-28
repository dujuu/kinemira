# Instalar Kinemira

Todo corre en Docker: la aplicación, la base de datos, los videos, el HTTPS, los respaldos y la limpieza diaria. No hay que instalar
Python, Node ni Postgres en el servidor.

## 1. Requisitos

- Linux de 64 bits (x86_64), con acceso `sudo`.
- Docker Engine con Docker Compose 2.20 o más nuevo. Además `bash`, `curl`, `openssl` y `flock` (suelen venir instalados).
- 4 núcleos, 8 GB de memoria y 20 GB de disco libres. El análisis de la cámara usa el procesador del servidor: medido en un equipo de
  8 núcleos, 5 personas a la vez funcionan bien y con 10 ya se nota más lento.
- Puertos 80 y 443 libres, y un nombre de dominio que apunte al servidor.
- **HTTPS obligatorio:** los navegadores no permiten usar la cámara sin él.

## 2. Instalar

Con el paquete `kinemira-<versión>.tar` (trae las imágenes: no necesita internet):

```bash
sha256sum -c kinemira-<versión>.tar.sha256      # opcional: comprueba que llegó completo
tar xf kinemira-<versión>.tar && cd kinemira-<versión>
```

Desde el repositorio es igual, pero la primera vez construye la imagen y necesita internet.

Después, **una** de estas líneas, según quién ponga el HTTPS:

| Caso | Comando |
|---|---|
| La institución entrega el certificado | `sudo ./instalar.sh kinemira.ejemplo.cl --certificado cert.pem clave.pem` |
| Hay un proxy institucional que ya pone el HTTPS | `sudo ./instalar.sh kinemira.ejemplo.cl --proxy 10.0.0.5` |
| El servidor es visible desde internet: el certificado se pide y renueva solo | `sudo ./instalar.sh kinemira.ejemplo.cl` |
| Prueba en la red interna, sin dominio | `sudo ./instalar.sh 10.0.0.20 --interno` (el navegador avisa la primera vez) |

- `cert.pem` debe traer el certificado del sitio seguido de los intermedios; `clave.pem`, la clave privada sin contraseña. El instalador revisa que
  correspondan entre sí y al dominio. Si entregan un solo archivo `.pfx`, se convierte así:
  `openssl pkcs12 -in sitio.pfx -nodes -nokeys -out cert.pem` y `openssl pkcs12 -in sitio.pfx -nodes -nocerts -out clave.pem`
  (si OpenSSL 3 lo rechaza, agregar `-legacy`).
- Con proxy institucional: debe reenviar al puerto 80 de este servidor, enviar `X-Forwarded-Proto: https` y `X-Forwarded-For`, permitir
  **WebSocket** y aceptar envíos de hasta 53 MB. En `--proxy` va la IP (o red) de ese proxy.
  Ejemplo para nginx al final de esta guía.
- Si los puertos 80 y 443 están ocupados: agregar `--puertos 8080 8443`.

Al terminar muestra la dirección, el usuario `admin` y una clave temporal. **Anótala: no se vuelve a mostrar.** Al entrar pide cambiarla.

## 3. Comprobar

1. Abrir la dirección desde otro equipo e iniciar sesión.
2. Crear una cuenta de kinesiólogo, un paciente y un programa, y probar un ejercicio con la cámara.
3. `sudo /opt/kinemira/dc ps`: todos los servicios en `Up`.

## 4. Uso diario

| Para | Comando |
|---|---|
| Ver el estado | `sudo /opt/kinemira/dc ps` |
| Ver los registros | `sudo /opt/kinemira/dc logs --tail 100` |
| Detener / volver a iniciar | `sudo /opt/kinemira/dc stop` / `sudo /opt/kinemira/dc start` |
| Actualizar | Descomprimir el paquete nuevo y ejecutar `sudo ./instalar.sh` (respalda antes; conserva datos y claves) |
| Renovar el certificado institucional | Repetir la línea de instalación con los archivos nuevos |
| Reponer un respaldo | `sudo DEPLOY_PATH=/opt/kinemira /opt/kinemira/app/deploy/restaurar.sh /opt/kinemira/respaldos/<archivo>.dump` |

Al reiniciar el servidor, Kinemira vuelve sola si Docker arranca con el sistema (`sudo systemctl enable docker`).

**Nunca ejecutar `docker compose down -v` ni `docker volume prune -a`:** borran la base y los videos.

## 5. Datos y respaldos

- Todo queda en `/opt/kinemira` y en volúmenes de Docker. Solo se publican los puertos 80 y 443; la base no es accesible desde fuera.
- Cada día se guarda un respaldo de la base en `/opt/kinemira/respaldos` (se conservan 14 días). **Hay que copiar esa carpeta a otro
  equipo:** si falla el disco, se pierden la base y sus respaldos.
- Los videos de ejercicios se borran solos a los 14 días y no se respaldan.
- `/opt/kinemira/.env` contiene las claves. Guardar una copia en un lugar seguro y no enviarla por correo.

## 6. Problemas comunes

| Síntoma | Qué revisar |
|---|---|
| «la instalación no terminó» | `/opt/kinemira/instalacion.log`. Se puede volver a ejecutar `instalar.sh` sin riesgo |
| «el puerto 80 ya lo usa otro programa» | Suele ser Apache o nginx: detenerlo o usar `--puertos` |
| La página redirige sin fin | Falta la IP del proxy institucional en `--proxy`, o el proxy no envía `X-Forwarded-Proto: https` |
| La cámara no se activa | La dirección debe empezar con `https://` y la persona debe aceptar el permiso del navegador |
| La cámara se conecta y se corta | El proxy institucional no permite WebSocket |

### Empezar de cero

Solo si la **primera** instalación se cortó a la mitad (por ejemplo, un corte de luz) y todavía no hay datos. **Borra la base y los videos:**

```bash
sudo /opt/kinemira/dc down -v                          # borra la base y los videos
sudo mv /opt/kinemira /opt/kinemira-fallida            # aparta la configuración
```

Más detalle (arquitectura, vuelta atrás, despliegue automático): `DEPLOYMENT.md`.

## Anexo: ejemplo de nginx como proxy institucional

Probado con Kinemira instalada con `--proxy <IP de este nginx>`. Cambiar el nombre, los certificados y la IP del servidor:

```nginx
map $http_upgrade $conexion { default upgrade; '' close; }
server {
    listen 443 ssl;
    server_name kinemira.ejemplo.cl;
    ssl_certificate     /ruta/cert.pem;
    ssl_certificate_key /ruta/clave.pem;
    client_max_body_size 53m;
    location / {
        proxy_pass http://10.0.0.20:80;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $conexion;
        proxy_read_timeout 3600s;
        proxy_buffering off;
    }
}
```
