"""Almacén de los videos de los ejercicios: un bucket PRIVADO de Supabase Storage (sin políticas, solo entra el servidor).

El navegador nunca recibe una URL del bucket: el video se sirve por las rutas de la aplicación, que comprueban de quién es.
Este módulo solo sabe subir, bajar y borrar archivos; qué fila les corresponde y cuándo se borran lo decide
``services/grabaciones.py``. Va con el cliente de la clave de servicio (``app.supabase``).
"""

import re

BUCKET = "grabaciones"
EXTENSIONES = {"video/webm": "webm", "video/mp4": "mp4"}      # lo único que se guarda
_SESION = re.compile(r"[A-Za-z0-9-]{8,64}")                  # un uuid; nada de «.», «/» ni espacios: no se puede armar «../»


def normalizar_mime(mime):
    """Tipo de medio sin parámetros y en minúsculas («Video/WebM; codecs=vp9» -> «video/webm»); None si no es un texto."""
    if not isinstance(mime, str):
        return None
    return mime.split(";", 1)[0].strip().lower() or None


def sesion_valida(sesion_camara):
    return isinstance(sesion_camara, str) and _SESION.fullmatch(sesion_camara) is not None


def ruta_de(id_paciente, sesion_camara, mime):
    """Ruta del archivo dentro del bucket: ``<paciente>/<sesion>.<webm|mp4>``.

    Se arma solo con un id entero, un identificador de sesión y la extensión que corresponde al tipo permitido, así que ni un
    nombre de archivo ni un ticket alterado pueden salirse de la carpeta del paciente (``ValueError`` si algo no calza)."""
    if isinstance(id_paciente, bool) or not isinstance(id_paciente, int) or id_paciente < 1:
        raise ValueError("Id de paciente inválido")
    if not sesion_valida(sesion_camara):
        raise ValueError("Identificador de sesión inválido")
    extension = EXTENSIONES.get(normalizar_mime(mime))
    if extension is None:
        raise ValueError("Tipo de video no permitido")
    return f"{id_paciente}/{sesion_camara}.{extension}"


class YaExiste(Exception):
    """Ya hay un archivo en esa ruta: otro envío de la misma sesión llegó primero y no se le pisa."""


def _es_duplicado(error):
    """Storage contesta 409 «Duplicate» (``The resource already exists``) cuando se sube sin ``upsert`` a una ruta que ya existe."""
    texto = f"{getattr(error, 'status', '')} {getattr(error, 'code', '')} {error}".lower()
    return str(getattr(error, "status", "")) == "409" or "duplicate" in texto or "already exists" in texto


class ArchivoAusente(Exception):
    """El almacén responde pero no tiene ese archivo (la fila sigue y el archivo ya no está). No es una falla del almacén."""


def _es_objeto_ausente(error):
    """Storage contesta 404 «Object not found» si falta el archivo; con un bucket que no existe contesta 404 «Bucket not found» (eso SÍ es una falla)."""
    texto = f"{getattr(error, 'code', '')} {getattr(error, 'message', '')} {error}".lower()
    return "object not found" in texto or (str(getattr(error, "status", "")) == "404" and "bucket" not in texto)


class AlmacenVideo:
    """Subir, bajar y borrar archivos del bucket privado de videos."""

    ruta_de = staticmethod(ruta_de)

    def __init__(self, cliente, bucket=BUCKET):
        self._cliente = cliente
        self._bucket = bucket

    def _archivos(self):
        return self._cliente.storage.from_(self._bucket)

    def subir(self, ruta, datos, mime):
        """Guarda ``datos`` (bytes) en ``ruta``. Nunca reemplaza: si ya había un archivo ahí, lanza ``YaExiste``.

        Sin ``upsert`` a propósito: dos envíos de la misma sesión que pasan a la vez la comprobación «¿ya hay video?» no pueden pisarse
        el archivo, y la fila queda describiendo el que existe."""
        try:
            self._archivos().upload(ruta, datos, {"content-type": normalizar_mime(mime) or "application/octet-stream", "upsert": "false"})
        except Exception as error:
            if _es_duplicado(error):
                raise YaExiste(ruta) from error
            raise

    def bajar(self, ruta):
        """Los bytes del archivo. Lanza ``ArchivoAusente`` si el almacén no lo tiene (y cualquier otra excepción si el almacén falla)."""
        try:
            return self._archivos().download(ruta)
        except Exception as error:
            if _es_objeto_ausente(error):
                raise ArchivoAusente(ruta) from error
            raise

    def borrar(self, ruta):
        """Borra el archivo; si ya no estaba, no es un error (la purga se puede repetir)."""
        self._archivos().remove([ruta])


_almacen = None


def get_almacen():
    """Almacén compartido de la aplicación (o el inyectado con ``set_almacen``)."""
    global _almacen
    if _almacen is None:
        from app import supabase
        _almacen = AlmacenVideo(supabase)
    return _almacen


def set_almacen(almacen):
    """Reemplaza el almacén compartido (pruebas); None lo restablece."""
    global _almacen
    _almacen = almacen
