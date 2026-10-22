"""Reglas de la biblioteca de ejercicios (sin Flask ni base de datos)."""

from app.constants import CATEGORIAS_EJERCICIO
from app.utils.texto import normalizar

_LARGO_BUSQUEDA = 100


def consulta_de_biblioteca(q, categoria):
    """``(texto_normalizado, categoria)`` listos para el repositorio.

    El texto se recorta y se pasa a minusculas sin tildes (igual que la columna ``busqueda`` de la
    base); una categoria que no sea del catalogo se ignora en vez de fallar."""
    texto = normalizar((q or "").strip()[:_LARGO_BUSQUEDA]).strip()
    valida = categoria if categoria in {clave for clave, _ in CATEGORIAS_EJERCICIO} else None
    return texto, valida
