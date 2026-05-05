"""Herramienta de clima usando wttr.in (sin API key)."""

import requests


def obtener_clima(ciudad: str = "Rosario") -> str:
    """Obtiene el clima actual de una ciudad."""
    try:
        # Formato línea simple: "Rosario: ⛅ +20°C"
        r = requests.get(
            f"https://wttr.in/{ciudad}?format=3",
            timeout=8,
            headers={"Accept-Language": "es"},
        )
        r.raise_for_status()
        return r.text.strip()
    except requests.Timeout:
        return f"Timeout al obtener clima de {ciudad}."
    except Exception as e:
        return f"No se pudo obtener el clima: {e}"


def pronostico(ciudad: str = "Rosario") -> str:
    """Pronóstico extendido de 3 días (texto compacto)."""
    try:
        r = requests.get(
            f"https://wttr.in/{ciudad}?format=%l:+%c+%t+%h+%w",
            timeout=8,
        )
        r.raise_for_status()
        return r.text.strip()
    except Exception as e:
        return f"No se pudo obtener el pronóstico: {e}"
