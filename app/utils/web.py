"""Helpers HTTP compartidos por los blueprints."""

from flask import url_for

HOME_POR_ROL = {"Administrador": "admin.inicio", "Kinesiologo": "kine.inicio", "Paciente": "mi.inicio"}


def home_url(rol=None):
    endpoint = HOME_POR_ROL.get(rol)
    return url_for(endpoint) if endpoint else url_for("auth.login")


def sin_cache(respuesta):
    """Para respuestas con datos que no deben quedar en el historial (claves temporales)."""
    respuesta.headers["Cache-Control"] = "no-store"
    respuesta.headers["Pragma"] = "no-cache"
    return respuesta
