"""Herramientas de pantalla: screenshot + análisis visual y apertura de apps."""

import subprocess
from pathlib import Path


def analizar_pantalla(pregunta: str = "Describe detalladamente lo que ves en pantalla.") -> str:
    """Toma un screenshot del monitor principal y lo analiza con el modelo de visión."""
    try:
        import mss, base64, io
        from PIL import Image
        from config.config import OLLAMA_HOST, OLLAMA_MODEL_VISION, OLLAMA_TIMEOUT
        import requests

        with mss.mss() as sct:
            monitor    = sct.monitors[1]   # monitor principal
            screenshot = sct.grab(monitor)
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

        img.thumbnail((1280, 720))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()

        payload = {
            "model":    OLLAMA_MODEL_VISION,
            "messages": [{"role": "user", "content": pregunta, "images": [b64]}],
            "stream":   False,
        }
        resp = requests.post(f"{OLLAMA_HOST}/api/chat", json=payload, timeout=OLLAMA_TIMEOUT)
        return resp.json().get("message", {}).get("content", "Sin respuesta del modelo de visión.")

    except ImportError as e:
        return f"Falta dependencia: {e}. Instala: pip install mss pillow"
    except Exception as e:
        return f"Error al analizar pantalla: {e}"


_APP_MAP = {
    "chrome":      "chrome",
    "edge":        "msedge",
    "firefox":     "firefox",
    "vscode":      "code",
    "code":        "code",
    "notepad":     "notepad",
    "calculadora": "calc",
    "calc":        "calc",
    "explorador":  "explorer",
    "explorer":    "explorer",
    "terminal":    "wt",
    "powershell":  "powershell",
    "cmd":         "cmd",
    "spotify":     "spotify",
    "discord":     "discord",
    "obsidian":    "obsidian",
    "word":        "winword",
    "excel":       "excel",
    "outlook":     "outlook",
    "teams":       "teams",
    "task manager":"taskmgr",
}


def abrir_aplicacion(nombre: str, ruta_extra: str = "") -> str:
    """Abre una aplicación de Windows por nombre o ruta."""
    exe = _APP_MAP.get(nombre.lower().strip(), nombre)
    cmd = f'"{exe}" {ruta_extra}'.strip() if ruta_extra else exe
    try:
        subprocess.Popen(cmd, shell=True)
        return f"Abriendo {nombre}..."
    except Exception as e:
        return f"No se pudo abrir {nombre}: {e}"


def enviar_notificacion(titulo: str, mensaje: str) -> str:
    """Muestra una notificación toast de Windows."""
    ps = f"""
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] | Out-Null
    $template = [Windows.UI.Notifications.ToastTemplateType]::ToastText02
    $xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($template)
    $xml.GetElementsByTagName('text')[0].AppendChild($xml.CreateTextNode('{titulo}')) | Out-Null
    $xml.GetElementsByTagName('text')[1].AppendChild($xml.CreateTextNode('{mensaje}')) | Out-Null
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('ZORRO').Show($toast)
    """
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return f"Notificación enviada: {titulo}"
    except Exception as e:
        return f"Error enviando notificación: {e}"
