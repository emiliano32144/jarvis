"""
ZORRO - Web UI Server
Flask + Socket.IO para streaming de respuestas en tiempo real.
"""

import threading
import time
from pathlib import Path

import psutil
from flask import Flask, render_template
from flask_socketio import SocketIO, emit

from config.config import HARDWARE, USER_NAME, OLLAMA_MODEL_PRIMARY

_cerebro  = None
_memory   = None
_voz      = None
_recorder = None
_whisper  = None
_wake     = None
_start    = time.time()
_shutdown_timer = None
_connected_clients = 0

app      = Flask(__name__, template_folder="templates", static_folder="static")
app.config["SECRET_KEY"] = "zorro-stark-2025"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")


# ── Rutas ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html",
                           user=USER_NAME,
                           model=OLLAMA_MODEL_PRIMARY)


# ── Socket events ─────────────────────────────────────────────────────────────

@socketio.on("disconnect")
def on_disconnect():
    global _connected_clients, _shutdown_timer
    _connected_clients = max(0, _connected_clients - 1)
    if _connected_clients == 0:
        # Si nadie reconecta en 6 segundos → apagar
        def _do_shutdown():
            import os
            os._exit(0)
        _shutdown_timer = threading.Timer(6.0, _do_shutdown)
        _shutdown_timer.daemon = True
        _shutdown_timer.start()


@socketio.on("connect")
def on_connect():
    global _connected_clients, _shutdown_timer
    _connected_clients += 1
    if _shutdown_timer:
        _shutdown_timer.cancel()
        _shutdown_timer = None
    mem_active = _memory is not None
    mem_msgs   = _memory.total_messages() if _memory else 0
    emit("ready", {
        "user":       USER_NAME,
        "model":      OLLAMA_MODEL_PRIMARY,
        "mem_active": mem_active,
        "mem_msgs":   mem_msgs,
        "gpu":        HARDWARE["gpu"],
        "vram":       HARDWARE["gpu_vram_gb"],
    })
    # Briefing de arranque en background (SID capturado en contexto de request)
    try:
        from flask import request as _req
        sid = _req.sid
    except Exception:
        sid = None
    threading.Thread(target=_emit_briefing, args=(sid,), daemon=True).start()


def _emit_briefing(sid):
    """Genera y emite el briefing de arranque: hora + clima + último git commit."""
    import datetime
    from config.config import USER_TIMEZONE

    try:
        now = datetime.datetime.now()
        hora = now.strftime("%H:%M")
        dia  = ["lunes","martes","miércoles","jueves","viernes","sábado","domingo"][now.weekday()]
        fecha = now.strftime(f"{dia} %d/%m/%Y")

        # Clima
        from herramientas.clima import obtener_clima
        clima = obtener_clima()

        # Último commit de GOTY o Filo
        from herramientas.codigo import git_info
        git_goty = git_info("C:/Users/emiur/GOTY")
        git_filo = git_info("C:/Users/emiur/filo")
        git_bits = []
        for label, info in [("GOTY", git_goty), ("Filo", git_filo)]:
            lines = [l for l in info.splitlines() if l.strip()]
            if lines and "No es un repositorio" not in info:
                git_bits.append(f"**{label}:** {lines[1] if len(lines) > 1 else lines[0]}")

        lines = [f"**{hora}** · {fecha}", f"**Clima:** {clima}"]
        if git_bits:
            lines.append("**Git:**")
            lines.extend(f"  {b}" for b in git_bits)

        briefing = "\n".join(lines)
        socketio.emit("briefing", {"text": briefing}, to=sid)
    except Exception as e:
        socketio.emit("briefing", {"text": f"Briefing no disponible: {e}"}, to=sid)


@socketio.on("chat")
def on_chat(data):
    query = (data.get("text") or "").strip()
    if not query or not _cerebro:
        return

    try:
        from cerebro.agente import Agente
    except Exception as e:
        emit("error", {"text": f"Error al cargar Agente: {e}"})
        return

    agente    = Agente(_cerebro)
    use_voice = _voz is not None and getattr(_voz, "enabled", False)

    if use_voice:
        from voz.tts_manager import extract_sentences
        speaker = _voz.sentence_speaker()
        speaker.__enter__()
        tts_buf = ""

    def on_tool_call(name, args):
        arg_str = ", ".join(f"{k}={v!r}" for k, v in (args or {}).items())
        emit("tool_call", {"name": name, "args": arg_str})

    def on_tool_result(name, result):
        preview = result[:300] + "..." if len(result) > 300 else result
        emit("tool_result", {"name": name, "result": preview})

    full_response = ""
    try:
        for chunk in agente.stream(query, on_tool_call=on_tool_call, on_tool_result=on_tool_result):
            full_response += chunk
            emit("chunk", {"text": chunk})
            if use_voice:
                tts_buf += chunk
                sentences, tts_buf = extract_sentences(tts_buf)
                for s in sentences:
                    speaker.feed(s)
    except Exception as e:
        emit("error", {"text": str(e)})
        return
    finally:
        if use_voice:
            if "tts_buf" in dir() and tts_buf.strip():
                speaker.feed(tts_buf)
            if "speaker" in dir():
                speaker.__exit__(None, None, None)

    emit("done", {"text": full_response})

    if _memory and full_response:
        _memory.save_turn(query, full_response)


@socketio.on("chat_image")
def on_chat_image(data):
    """Recibe texto + imagen en base64 y los manda al modelo de visión."""
    query    = (data.get("text") or "Describe esta imagen en detalle.").strip()
    b64_data = (data.get("image") or "")

    # Quitar encabezado data:image/...;base64, si viene del frontend
    if "," in b64_data:
        b64_data = b64_data.split(",", 1)[1]

    if not b64_data or not _cerebro:
        emit("error", {"text": "No se recibió imagen o el cerebro no está listo."})
        return

    full_response = ""
    try:
        for chunk in _cerebro.stream_chat_vision(query, b64_data):
            full_response += chunk
            emit("chunk", {"text": chunk})
    except Exception as e:
        emit("error", {"text": str(e)})
        return

    emit("done", {"text": full_response})

    if _memory and full_response:
        _memory.save_turn(f"[imagen] {query}", full_response)


@socketio.on("command")
def on_command(data):
    cmd = (data.get("cmd") or "").strip().lower()

    if cmd == "toggle_voz":
        if _voz:
            enabled = _voz.toggle()
            emit("system_msg", {"text": f"VOZ {'ACTIVADA' if enabled else 'DESACTIVADA'}"})
        else:
            emit("system_msg", {"text": "VOZ no disponible"})

    elif cmd == "clear":
        emit("clear_chat")

    elif cmd == "gpu":
        _check_gpu_emit()

    elif cmd == "wake_on":
        if _wake and not getattr(_wake, "_running", False):
            _wake.start()
        emit("system_msg", {"text": "🎤 Wake word ACTIVADO — di 'Zorro'"})

    elif cmd == "wake_off":
        if _wake:
            _wake.stop()
        emit("system_msg", {"text": "🔇 Wake word DESACTIVADO"})

    elif cmd == "shutdown":
        import os, sys
        socketio.emit("system_msg", {"text": "ZORRO apagándose..."})
        time.sleep(0.5)
        os._exit(0)


@socketio.on("voice_audio")
def on_voice_audio(data):
    """Recibe audio grabado desde el browser (base64 webm) y transcribe."""
    import base64, tempfile, os
    b64 = data.get("data", "")
    if not b64 or not _whisper:
        emit("system_msg", {"text": "🎤 Whisper no disponible."})
        return
    # Quitar encabezado data:audio/...;base64,
    raw = b64.split(",", 1)[-1]
    audio_bytes = base64.b64decode(raw)
    suffix = ".webm"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            f.write(audio_bytes)
            tmp_path = f.name
        text = _whisper.transcribe_file(tmp_path).strip()
        emit("recording_end", {"text": text})
    except Exception as e:
        emit("recording_end", {"text": ""})
        emit("system_msg", {"text": f"Error transcribiendo: {e}"})
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


def _do_record_and_send():
    """Graba con sounddevice, transcribe y emite (usado por wake word)."""
    if not _recorder or not _whisper:
        return
    socketio.emit("recording_start", {})
    try:
        audio = _recorder.record()
        if audio is None or len(audio) == 0:
            socketio.emit("recording_end", {"text": ""})
            return
        text = _whisper.transcribe(audio).strip()
        socketio.emit("recording_end", {"text": text})
    except Exception as e:
        socketio.emit("recording_end", {"text": ""})
        socketio.emit("system_msg", {"text": f"Error de micrófono: {e}"})


def _check_gpu_emit():
    import requests, subprocess
    from config.config import OLLAMA_HOST
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/ps", timeout=5)
        for m in r.json().get("models", []):
            name = m.get("name", "?")
            size = m.get("size", 0) / 1e9
            vram = m.get("size_vram", 0) / 1e9
            pct  = (vram / size * 100) if size > 0 else 0
            socketio.emit("system_msg", {
                "text": f"GPU · {name}  {vram:.1f}/{size:.1f}GB VRAM ({pct:.0f}%)"
            })
    except Exception:
        pass
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5
        )
        if r.returncode == 0:
            parts = [p.strip() for p in r.stdout.strip().split(",")]
            if len(parts) == 4:
                n, used, total, util = parts
                socketio.emit("system_msg", {
                    "text": f"{n}  {int(used):,}/{int(total):,} MB  util {util}%"
                })
    except Exception:
        pass


# ── Stats broadcaster (background thread) ────────────────────────────────────

def _stats_loop():
    while True:
        time.sleep(2)
        cpu = psutil.cpu_percent()
        mem = psutil.virtual_memory()
        elapsed = int(time.time() - _start)
        h, r = divmod(elapsed, 3600)
        m, s = divmod(r, 60)
        socketio.emit("stats", {
            "cpu":     cpu,
            "ram_pct": mem.percent,
            "ram_use": round(mem.used  / (1024**3), 1),
            "ram_tot": round(mem.total / (1024**3), 0),
            "uptime":  f"{h:02d}:{m:02d}:{s:02d}",
        })


# ── Entry point ───────────────────────────────────────────────────────────────

def init(cerebro, memory=None, voz=None, recorder=None, whisper=None, wake=None):
    global _cerebro, _memory, _voz, _recorder, _whisper, _wake
    _cerebro  = cerebro
    _memory   = memory
    _voz      = voz
    _recorder = recorder
    _whisper  = whisper
    _wake     = wake


def _wake_loop():
    """Loop del wake detector — solo corre si _wake está activo."""
    if not _wake:
        return
    while True:
        # Esperar a que el frontend active la escucha (via comando "wake_on")
        if not getattr(_wake, "_running", False):
            time.sleep(0.5)
            continue
        detected = _wake.wait_for_wake(timeout=1.0)
        if detected:
            socketio.emit("wake_detected", {})
            _wake.resume()


def run(host="127.0.0.1", port=5174):
    threading.Thread(target=_stats_loop, daemon=True).start()
    threading.Thread(target=_wake_loop,  daemon=True).start()
    socketio.run(app, host=host, port=port, debug=False,
                 use_reloader=False, log_output=False, allow_unsafe_werkzeug=True)
