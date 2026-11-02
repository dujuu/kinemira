"""Fechas, numeros y edades en espanol de Chile (Babel + dateutil).

Funciones puras (sin Flask) y los filtros de Jinja que las exponen.
"""

import math
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from babel.dates import format_date, format_datetime
from babel.numbers import format_decimal
from dateutil.relativedelta import relativedelta

LOCALE = "es_CL"
ZONA = ZoneInfo("America/Santiago")


def hoy():
    return datetime.now(ZONA).date()


def ahora():
    """Instante actual con la zona de Chile (para fechar lo que se genera)."""
    return datetime.now(ZONA)


def a_fecha(valor):
    """date desde date/datetime/'YYYY-MM-DD...'; None si no es interpretable."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


def a_datetime_local(valor):
    """datetime en la zona de Chile desde ISO-8601 (o datetime); None si no se puede."""
    if not valor:
        return None
    if isinstance(valor, str):
        try:
            valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(valor, datetime):
        return None
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(ZONA)


def a_numero(valor):
    """float desde numero o texto con coma/punto decimal; None si no es finito."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = float(str(valor).strip().replace(",", ".")) if not isinstance(valor, (int, float)) else float(valor)
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None


def edad(nacimiento):
    fecha = a_fecha(nacimiento)
    return relativedelta(hoy(), fecha).years if fecha else None


# ----------------------------------------------------------------- Filtros Jinja
def fecha_hora(valor, vacio="Sin registro"):
    f = a_datetime_local(valor)
    return format_datetime(f, "d MMM y, HH:mm", locale=LOCALE) if f else vacio


def fecha_corta(valor, vacio="Sin registro"):
    f = a_datetime_local(valor)
    return format_date(f, "d MMM y", locale=LOCALE) if f else vacio


def fecha_dia(valor, largo=False, vacio="No registrada"):
    f = a_fecha(valor)
    if f is None:
        return vacio
    return format_date(f, "d 'de' MMMM 'de' y" if largo else "d MMM y", locale=LOCALE)


def edad_texto(valor, vacio=""):
    anios = edad(valor)
    if anios is None:
        return vacio
    return f"{anios} año{'' if anios == 1 else 's'}"


def numero_texto(valor):
    """'62,5' / '1,55' / '' (sin ceros sobrantes, coma decimal)."""
    numero = a_numero(valor)
    return "" if numero is None else format_decimal(numero, "0.##", locale=LOCALE)


def decimal_es(valor, vacio="No registrado"):
    return numero_texto(valor) or vacio


FILTROS = {
    "fecha_hora": fecha_hora, "fecha_corta": fecha_corta, "fecha_dia": fecha_dia,
    "edad_texto": edad_texto, "decimal_es": decimal_es,
}
