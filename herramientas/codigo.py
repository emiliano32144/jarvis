"""Herramientas de código: búsqueda en archivos y git."""

import subprocess
from pathlib import Path

_ALLOWED_ROOT = Path("C:/Users/emiur")


def _safe(path_str: str) -> Path | None:
    try:
        p = Path(path_str).resolve()
        if str(p).startswith(str(_ALLOWED_ROOT)):
            return p
    except Exception:
        pass
    return None


def buscar_en_archivos(directorio: str, texto: str, extension: str = "") -> str:
    """Busca texto dentro de archivos de un directorio (tipo grep)."""
    p = _safe(directorio)
    if not p or not p.exists():
        return f"Directorio no accesible: {directorio}"

    patron  = f"**/*.{extension}" if extension else "**/*"
    results = []

    for archivo in p.glob(patron):
        if not archivo.is_file():
            continue
        # Saltar binarios y archivos grandes
        if archivo.suffix.lower() in (".png", ".jpg", ".gif", ".exe", ".dll", ".zip", ".pyc"):
            continue
        try:
            content = archivo.read_text(encoding="utf-8", errors="replace")
            for i, line in enumerate(content.splitlines(), 1):
                if texto.lower() in line.lower():
                    rel = archivo.relative_to(p)
                    results.append(f"{rel}:{i}  {line.strip()[:120]}")
                    if len(results) >= 40:
                        break
        except Exception:
            continue
        if len(results) >= 40:
            break

    if not results:
        return f"'{texto}' no encontrado en {directorio}"
    return "\n".join(results)


def git_info(directorio: str = "C:/Users/emiur") -> str:
    """Muestra el estado de git: branch, últimos commits y cambios pendientes."""
    p = _safe(directorio)
    if not p:
        return "Directorio no accesible."
    parts = []
    for cmd in [
        ["git", "branch", "--show-current"],
        ["git", "log", "--oneline", "-5"],
        ["git", "status", "--short"],
    ]:
        try:
            r = subprocess.run(cmd, cwd=str(p), capture_output=True, text=True, timeout=8)
            if r.stdout.strip():
                parts.append(r.stdout.strip())
        except Exception:
            pass
    return "\n---\n".join(parts) if parts else "No es un repositorio git o no hay git disponible."
