"""Ejecuta comandos de terminal con lista de bloqueo para comandos destructivos."""

import subprocess

_BLOQUEADOS = [
    "rm -rf", "rmdir /s", "del /f /s", "format", "shutdown",
    "reg delete", "bcdedit", ":(){:|:&};:",
]


def ejecutar_comando(comando: str, timeout: int = 20) -> str:
    cmd_lower = comando.lower()
    for blq in _BLOQUEADOS:
        if blq in cmd_lower:
            return f"Comando bloqueado por seguridad: contiene '{blq}'"

    try:
        result = subprocess.run(
            comando,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            cwd="C:/Users/emiur",
        )
        out = result.stdout.strip()
        err = result.stderr.strip()
        if out and err:
            return f"{out}\n[stderr] {err}"
        return out or err or "(sin salida)"
    except subprocess.TimeoutExpired:
        return f"Tiempo agotado ({timeout}s)"
    except Exception as e:
        return f"Error: {e}"
