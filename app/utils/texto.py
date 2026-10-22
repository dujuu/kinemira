"""Normalizacion de texto para busquedas sin distinguir tildes ni mayusculas."""

import unicodedata


def normalizar(texto):
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold()
