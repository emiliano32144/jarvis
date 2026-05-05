"""Acceso al sistema de archivos — solo rutas dentro del home del usuario."""

from pathlib import Path

# Directorios permitidos
_ALLOWED = [
    Path("C:/Users/emiur"),
]

def _safe(path_str: str) -> Path | None:
    try:
        p = Path(path_str).resolve()
        if any(str(p).startswith(str(d)) for d in _ALLOWED):
            return p
    except Exception:
        pass
    return None


def leer_archivo(ruta: str) -> str:
    p = _safe(ruta)
    if not p:
        return f"Acceso denegado o ruta inválida: {ruta}"
    if not p.exists():
        return f"Archivo no encontrado: {ruta}"
    if p.is_dir():
        return f"Es un directorio, usa listar_directorio: {ruta}"
    try:
        content = p.read_text(encoding="utf-8", errors="replace")
        if len(content) > 8000:
            content = content[:8000] + f"\n\n[... truncado, {len(content)} chars total]"
        return content
    except Exception as e:
        return f"Error leyendo {ruta}: {e}"


def escribir_archivo(ruta: str, contenido: str) -> str:
    p = _safe(ruta)
    if not p:
        return f"Acceso denegado o ruta inválida: {ruta}"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(contenido, encoding="utf-8")
        return f"Archivo guardado: {ruta} ({len(contenido)} chars)"
    except Exception as e:
        return f"Error escribiendo {ruta}: {e}"


def listar_directorio(ruta: str = "C:/Users/emiur", patron: str = "*") -> str:
    p = _safe(ruta)
    if not p:
        return f"Acceso denegado: {ruta}"
    if not p.exists():
        return f"Directorio no encontrado: {ruta}"
    try:
        items = sorted(p.glob(patron))[:60]
        if not items:
            return "Directorio vacío."
        lines = []
        for item in items:
            tag  = "DIR " if item.is_dir() else "FILE"
            size = f"  {item.stat().st_size // 1024}KB" if item.is_file() else ""
            lines.append(f"[{tag}] {item.name}{size}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error listando {ruta}: {e}"
