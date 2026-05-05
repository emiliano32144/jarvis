"""Recordatorios con alarma — dispara notificación toast tras N minutos."""

import threading
from .pantalla import enviar_notificacion

_active = {}  # type: dict[str, threading.Timer]


def recordar(mensaje: str, minutos: float = 5, nombre: str = "") -> str:
    """
    Programa una notificación toast para dentro de N minutos.
    nombre: identificador opcional para poder cancelarlo.
    """
    segundos = max(1, int(minutos * 60))
    key = nombre or mensaje[:30]

    def _fire():
        enviar_notificacion("⏰ Recordatorio ZORRO", mensaje)
        _active.pop(key, None)

    # Cancelar si ya existe uno con el mismo nombre
    if key in _active:
        _active[key].cancel()

    t = threading.Timer(segundos, _fire)
    t.daemon = True
    t.start()
    _active[key] = t

    mins_str = f"{int(minutos)} min" if minutos == int(minutos) else f"{minutos:.1f} min"
    return f"Recordatorio programado en {mins_str}: «{mensaje}»"


def cancelar_recordatorio(nombre: str) -> str:
    """Cancela un recordatorio pendiente por nombre."""
    t = _active.pop(nombre, None)
    if t:
        t.cancel()
        return f"Recordatorio '{nombre}' cancelado."
    return f"No hay recordatorio activo con nombre '{nombre}'."


def listar_recordatorios() -> str:
    """Lista los recordatorios pendientes."""
    if not _active:
        return "No hay recordatorios pendientes."
    return "Recordatorios activos:\n" + "\n".join(f"- {k}" for k in _active)
