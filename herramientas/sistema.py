"""Herramientas del sistema: portapapeles, procesos, fecha/hora."""

import subprocess
from datetime import datetime


def obtener_portapapeles() -> str:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
            capture_output=True, text=True, timeout=5, encoding="utf-8",
        )
        text = result.stdout.strip()
        if len(text) > 4000:
            text = text[:4000] + "\n[... truncado]"
        return text or "(portapapeles vacío)"
    except Exception as e:
        return f"Error: {e}"


def fecha_hora() -> str:
    now = datetime.now()
    return now.strftime("Hoy es %A %d de %B de %Y. Son las %H:%M:%S.")


def listar_procesos() -> str:
    try:
        import psutil
        procs = sorted(
            psutil.process_iter(["name", "memory_info"]),
            key=lambda p: p.info["memory_info"].rss if p.info["memory_info"] else 0,
            reverse=True,
        )[:12]
        lines = [f"{p.info['name']}  {p.info['memory_info'].rss // (1024**2)}MB" for p in procs]
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"
