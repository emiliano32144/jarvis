"""
ZORRO - Launcher Web
Arranca Flask en background + abre Chrome en modo app (sin barra de URL).
Ejecutar con: pythonw iniciar_web.py  (sin ventana de consola)
"""

import sys
import time
import threading
import subprocess
from pathlib import Path

# Forzar UTF-8 si hay consola
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).parent))

PORT = 5174
HOST = "127.0.0.1"

# ── 1. Inicializar módulos ────────────────────────────────────────────────────

from cerebro.llm_engine   import Cerebro
from config.config        import OLLAMA_HOST, OLLAMA_MODEL_PRIMARY

cerebro  = Cerebro(host=OLLAMA_HOST, model=OLLAMA_MODEL_PRIMARY)
memory   = None
voz      = None
recorder = None
whisper  = None

try:
    from memoria.memory_manager import MemoryManager
    memory = MemoryManager()
    memory.load()
    # Inyectar contexto de sesión anterior
    summary = memory.get_last_session_summary()
    if not summary:
        prev = memory.get_last_session_messages(limit=10)
        if prev:
            try:
                transcript = "\n".join(f"{m['role'].upper()}: {m['content'][:150]}" for m in prev)
                summary = cerebro.chat(
                    f"Resume en 2 frases esta conversación:\n{transcript}",
                    use_history=False,
                )
                memory.save_summary(summary)
            except Exception:
                pass
    if summary:
        cerebro.set_memory_context(summary=summary)
except Exception as e:
    print(f"[WARN] Memoria no disponible: {e}")

try:
    from voz.tts_manager import VozManager
    voz = VozManager()
    voz.load()
except Exception as e:
    print(f"[WARN] VOZ no disponible: {e}")

try:
    from oidos.whisper_manager import WhisperManager
    from oidos.recorder        import AudioRecorder
    from oidos.wake_detector   import WakeDetector
    whisper  = WhisperManager()
    whisper.load()
    recorder = AudioRecorder()
    wake     = WakeDetector(debug=False)
    wake.load()
except Exception as e:
    wake = None
    print(f"[WARN] OÍDOS no disponible: {e}")

# ── 2. Arrancar servidor Flask ────────────────────────────────────────────────

from interfaz.web_ui.app import init as web_init, run as web_run

web_init(cerebro=cerebro, memory=memory, voz=voz, recorder=recorder, whisper=whisper, wake=wake)

server_thread = threading.Thread(target=web_run, args=(HOST, PORT), daemon=True)
server_thread.start()
time.sleep(1.8)   # Esperar a que Flask esté listo

# ── 3. Abrir Chrome en modo app (ventana sin barra de URL) ───────────────────

URL = f"http://{HOST}:{PORT}"

chrome_candidates = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]

launched = False
for exe in chrome_candidates:
    if Path(exe).exists():
        subprocess.Popen([
            exe,
            f"--app={URL}",
            "--window-size=1280,820",
            "--window-position=80,40",
            "--disable-extensions",
            "--no-first-run",
        ])
        launched = True
        break

if not launched:
    import webbrowser
    webbrowser.open(URL)

# ── 4. Mantener vivo hasta que el usuario cierre ──────────────────────────────
import signal, os

def _on_exit(sig, frame):
    if memory:
        try:
            memory.close()
        except Exception:
            pass
    sys.exit(0)

signal.signal(signal.SIGTERM, _on_exit)
try:
    signal.signal(signal.SIGBREAK, _on_exit)   # Windows Ctrl+Break
except AttributeError:
    pass

# Bloquear el proceso principal indefinidamente
threading.Event().wait()
