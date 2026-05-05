"""
ZORRO - HUD Textual
Pantalla completa persistente con input integrado.
Paleta: cian #00D7FF (Stark) + ámbar #FFB000 (usuario)
"""

import time
import threading
from datetime import datetime

import psutil
from rich.text import Text

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Footer, Input, RichLog, Static
from textual import work, on

from config.config import USER_NAME, HARDWARE, OLLAMA_MODEL_PRIMARY


# ── CSS ───────────────────────────────────────────────────────────────────────

CSS = """
Screen {
    background: #000918;
    layers: base overlay;
}

#header {
    height: 3;
    background: #000918;
    border: solid #00D7FF;
    content-align: center middle;
    color: #00D7FF;
    text-style: bold;
}

#main {
    height: 1fr;
}

#sidebar {
    width: 28;
    border: solid #00D7FF;
    padding: 0 1;
    background: #000918;
}

#chat-col {
    width: 1fr;
    background: #000918;
}

#chat-log {
    height: 1fr;
    border: solid #00D7FF;
    background: #000918;
    padding: 0 1;
}

#stream-panel {
    height: auto;
    max-height: 10;
    border: solid #00D7FF;
    background: #000918;
    padding: 0 1;
    display: none;
}

#stream-panel.visible {
    display: block;
}

#input-row {
    height: 3;
    border: solid #00D7FF;
    background: #000918;
}

Input {
    background: #000918;
    color: #FFB000;
    border: none;
    padding: 0 1;
}

Input:focus {
    border: none;
}

#status {
    height: 1;
    background: #001525;
    color: #00D7FF;
    padding: 0 2;
    content-align: left middle;
}
"""


# ── Sidebar de sistema ────────────────────────────────────────────────────────

class SystemPanel(Static):
    """Panel lateral con stats del sistema, se actualiza cada segundo."""

    DEFAULT_CSS = "SystemPanel { height: 1fr; }"

    def __init__(self, start_time: float, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._start     = start_time
        self._mem_msgs  = 0
        self._mem_ok    = False

    def set_memory(self, active: bool, messages: int):
        self._mem_ok   = active
        self._mem_msgs = messages

    def on_mount(self):
        self.set_interval(1.0, self._tick)
        self._tick()

    def _tick(self):
        cpu     = psutil.cpu_percent()
        mem     = psutil.virtual_memory()
        ru      = mem.used  / (1024 ** 3)
        rt      = mem.total / (1024 ** 3)

        cpu_bar = self._bar(cpu)
        ram_bar = self._bar((ru / rt) * 100)
        uptime  = self._uptime()
        hora    = datetime.now().strftime("%H:%M:%S")

        if self._mem_ok:
            mem_line = f"[#00E676]ACTIVA[/#00E676]  [#00D7FF]{self._mem_msgs} msgs[/#00D7FF]"
        else:
            mem_line = "[dim]inactiva[/dim]"

        txt = Text.from_markup(
            f"[bold #00D7FF]▸ SISTEMA[/bold #00D7FF]\n\n"
            f"[#00D7FF]CPU   [/#00D7FF]{cpu_bar} {cpu:.0f}%\n"
            f"[#00D7FF]RAM   [/#00D7FF]{ram_bar}\n"
            f"      {ru:.1f}/{rt:.0f}G\n\n"
            f"[#00D7FF]GPU   [/#00D7FF]{HARDWARE['gpu']}\n"
            f"[#00D7FF]VRAM  [/#00D7FF]{HARDWARE['gpu_vram_gb']}GB\n\n"
            f"[#00D7FF]HORA  [/#00D7FF]{hora}\n"
            f"[#00D7FF]UPTIME[/#00D7FF]{uptime}\n\n"
            f"[#00D7FF]MEMORIA[/#00D7FF]\n"
            f"{mem_line}"
        )
        self.update(txt)

    def _bar(self, value: float, width: int = 12) -> str:
        filled = int((value / 100) * width)
        bar    = "█" * filled + "░" * (width - filled)
        if value < 70:
            return f"[#00E676]{bar}[/#00E676]"
        elif value < 90:
            return f"[#FFB000]{bar}[/#FFB000]"
        return f"[#FF4444]{bar}[/#FF4444]"

    def _uptime(self) -> str:
        e = int(time.time() - self._start)
        h, r = divmod(e, 3600)
        m, s = divmod(r, 60)
        return f" {h:02d}:{m:02d}:{s:02d}"


# ── App principal ─────────────────────────────────────────────────────────────

class ZorroHUD(App):
    """HUD full-screen de ZORRO — Textual."""

    CSS = CSS

    BINDINGS = [
        Binding("ctrl+c", "quit_app", "Salir", show=True),
        Binding("escape", "cancel_stream", "Cancelar", show=False),
    ]

    _status_text: reactive[str] = reactive("Sistema listo  ·  /help para comandos")

    def __init__(
        self,
        cerebro,
        memory=None,
        voz=None,
        recorder=None,
        whisper=None,
        oidos_ready: bool = False,
        voz_ready: bool = False,
    ):
        super().__init__()
        self._cerebro     = cerebro
        self._memory      = memory
        self._voz         = voz
        self._recorder    = recorder
        self._whisper     = whisper
        self._oidos_ready = oidos_ready
        self._voz_ready   = voz_ready
        self._start_time  = time.time()
        self._history     = []          # (user, assistant) tuples
        self._streaming   = False
        self._stream_buf  = ""

    # ── Layout ────────────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Static(
            f"  Z O R R O  ·  SISTEMA DE INTELIGENCIA ARTIFICIAL  "
            f"·  {USER_NAME}  ·  {OLLAMA_MODEL_PRIMARY}",
            id="header",
        )
        with Horizontal(id="main"):
            yield SystemPanel(self._start_time, id="sidebar")
            with Vertical(id="chat-col"):
                yield RichLog(id="chat-log", highlight=False, markup=True, wrap=True)
                yield Static("", id="stream-panel")
                yield Input(
                    placeholder=f"◆ [{USER_NAME}]  Escribe tu consulta o /help...",
                    id="cmd-input",
                )
        yield Static(id="status")

    def on_mount(self):
        self.query_one("#cmd-input").focus()
        # Actualizar estado de memoria en el sidebar
        if self._memory:
            sp = self.query_one(SystemPanel)
            sp.set_memory(active=True, messages=self._memory.total_messages())
        self._set_status("Sistema listo  ·  /help para comandos")
        self._log_info("ZORRO inicializado. ¿En qué puedo ayudarte, " + USER_NAME + "?")

    # ── Input ─────────────────────────────────────────────────────────────────

    @on(Input.Submitted, "#cmd-input")
    def on_submit(self, event: Input.Submitted):
        text = event.value.strip()
        event.input.value = ""
        if not text:
            return
        if text.startswith("/"):
            self._handle_command(text[1:].lower().strip())
        else:
            self._process_query(text)

    # ── Comandos ──────────────────────────────────────────────────────────────

    def _handle_command(self, cmd: str):
        if cmd in ("exit", "salir", "quit"):
            self.action_quit_app()
            return

        if cmd == "clear":
            self.query_one(RichLog).clear()
            return

        if cmd == "help":
            cmds = [
                ("/listen",   "Activar micrófono"),
                ("/siempre",  "Modo wake word"),
                ("/voz",      "Toggle voz en voz alta"),
                ("/gpu",      "Uso de VRAM"),
                ("/status",   "Refrescar estado"),
                ("/historia", "Últimas conversaciones"),
                ("/clear",    "Limpiar pantalla"),
                ("/exit",     "Salir"),
            ]
            self._log_system("── COMANDOS ──")
            for c, d in cmds:
                self._log_raw(f"  [#00D7FF]{c:<12}[/#00D7FF] [dim]{d}[/dim]")
            return

        if cmd == "status":
            self._log_system("El panel de sistema se actualiza en tiempo real.")
            return

        if cmd == "historia":
            if not self._history:
                self._log_system("No hay historial aún.")
            else:
                self._log_system("── HISTORIAL ──")
                for u, _ in self._history[-5:]:
                    self._log_raw(f"  [#FFB000]◆[/#FFB000] {u[:80]}")
            return

        if cmd in ("voz", "voice"):
            if self._voz_ready and self._voz:
                enabled = self._voz.toggle()
                self._log_system(f"VOZ {'ACTIVADA' if enabled else 'DESACTIVADA'}")
            else:
                self._log_system("VOZ no disponible.")
            return

        if cmd in ("listen", "escuchar"):
            if self._oidos_ready:
                self._handle_listen()
            else:
                self._log_system("OÍDOS no disponibles.")
            return

        if cmd in ("gpu", "vram"):
            self._check_gpu()
            return

        if cmd == "filo":
            self._log_system("FILO — SaaS de booking para barbershops")
            self._log_raw("  [dim]Stack: Supastarter · Supabase · Stripe · Resend[/dim]")
            return

        if cmd == "goty":
            self._log_system("GOTY — Sistema multi-agente de IA")
            self._log_raw("  [dim]Generador autónomo de productos PDF con presupuesto controlado[/dim]")
            return

        self._log_system(f"Comando desconocido: /{cmd}  —  escribe /help")

    # ── Query + streaming ─────────────────────────────────────────────────────

    def _process_query(self, query: str):
        if self._streaming:
            self._log_system("Espera a que termine la respuesta actual.")
            return
        self._stream_query(query)

    @work(thread=True)
    def _stream_query(self, query: str):
        """Worker en hilo separado para no bloquear la UI."""
        self._streaming = True
        self._stream_buf = ""

        self.call_from_thread(self._log_user, query)
        self.call_from_thread(self._set_status, "⟳  PROCESANDO...")

        # Mostrar panel de stream
        sp = self.query_one("#stream-panel")
        self.call_from_thread(sp.add_class, "visible")
        self.call_from_thread(sp.update, "[bold #00D7FF]◎ ZORRO[/bold #00D7FF]\n")

        full_response = ""
        use_voice = self._voz_ready and self._voz and self._voz.enabled

        if use_voice:
            from voz.tts_manager import VozManager, extract_sentences, SentenceSpeaker
            speaker = self._voz.sentence_speaker()
            speaker.__enter__()
            tts_buf = ""

        try:
            for chunk in self._cerebro.stream_chat(query):
                full_response += chunk
                self._stream_buf += chunk

                # Actualizar panel de stream en tiempo real
                preview = self._stream_buf[-800:] if len(self._stream_buf) > 800 else self._stream_buf
                self.call_from_thread(
                    sp.update,
                    f"[bold #00D7FF]◎ ZORRO[/bold #00D7FF]\n  {preview}[blink #00D7FF]▌[/blink #00D7FF]"
                )

                if use_voice:
                    tts_buf += chunk
                    sentences, tts_buf = extract_sentences(tts_buf)
                    for s in sentences:
                        speaker.feed(s)

            if use_voice:
                if tts_buf.strip():
                    speaker.feed(tts_buf)
                speaker.__exit__(None, None, None)

        except Exception as e:
            self.call_from_thread(self._log_error, f"Error: {e}")
            full_response = ""

        # Mover respuesta al log principal
        self.call_from_thread(sp.remove_class, "visible")
        self.call_from_thread(sp.update, "")
        if full_response:
            self.call_from_thread(self._log_zorro, full_response)

        self.call_from_thread(self._set_status, "Sistema listo  ·  /help para comandos")
        self._streaming = False

        # Guardar en historial y memoria
        if full_response:
            self._history.append((query, full_response))
            if self._memory:
                self._memory.save_turn(query, full_response)
                # Actualizar contador en sidebar
                sp_widget = self.query_one(SystemPanel)
                self.call_from_thread(
                    sp_widget.set_memory, True, self._memory.total_messages()
                )

    # ── Micrófono ─────────────────────────────────────────────────────────────

    @work(thread=True)
    def _handle_listen(self):
        import re
        current_state = {"value": "waiting"}

        self.call_from_thread(self._set_status, "◉  MICROFONO ACTIVO — HABLA AHORA")
        audio = None

        def update_status(state: str):
            current_state["value"] = state
            icons = {
                "voice":   "◉  GRABANDO — te escucho...",
                "silence": "◎  Silencio... parando pronto",
            }
            self.call_from_thread(
                self._set_status, icons.get(state, "○  Esperando voz...")
            )

        try:
            audio = self._recorder.record(on_status=update_status)
        except Exception:
            pass

        if audio is None or len(audio) == 0:
            self.call_from_thread(self._log_system, "No se detectó voz.")
            self.call_from_thread(self._set_status, "Sistema listo")
            return

        self.call_from_thread(self._set_status, "Transcribiendo...")
        try:
            text = self._whisper.transcribe(audio)
        except Exception as e:
            self.call_from_thread(self._log_error, f"Error al transcribir: {e}")
            self.call_from_thread(self._set_status, "Sistema listo")
            return

        clean = re.sub(r"(?i)^zorro[,.]?\s*", "", text.strip()).strip()
        if clean:
            self.call_from_thread(self._log_system, f"Escuché: {clean}")
            self.call_from_thread(self._process_query, clean)
        else:
            self.call_from_thread(self._log_system, "No se entendió nada.")
            self.call_from_thread(self._set_status, "Sistema listo")

    # ── GPU check ─────────────────────────────────────────────────────────────

    @work(thread=True)
    def _check_gpu(self):
        import requests, subprocess

        self.call_from_thread(self._log_system, "── GPU / VRAM ──")
        from config.config import OLLAMA_HOST
        try:
            r = requests.get(f"{OLLAMA_HOST}/api/ps", timeout=5)
            data = r.json()
            for m in data.get("models", []):
                name  = m.get("name", "?")
                size  = m.get("size", 0) / 1e9
                vram  = m.get("size_vram", 0) / 1e9
                pct   = (vram / size * 100) if size > 0 else 0
                tag   = "GPU ✓" if vram > 0 else "CPU (sin VRAM)"
                self.call_from_thread(
                    self._log_raw,
                    f"  [#00D7FF]{name}[/#00D7FF]  {size:.1f}GB total  "
                    f"{vram:.1f}GB VRAM ({pct:.0f}%)  [dim]{tag}[/dim]"
                )
        except Exception as e:
            self.call_from_thread(self._log_raw, f"  [dim]Ollama: {e}[/dim]")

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
                    self.call_from_thread(
                        self._log_raw,
                        f"  [#00D7FF]{n}[/#00D7FF]  {int(used):,}/{int(total):,} MB  "
                        f"util {util}%"
                    )
        except Exception:
            pass

    # ── Acciones ──────────────────────────────────────────────────────────────

    def action_quit_app(self):
        self.exit()

    def action_cancel_stream(self):
        if self._streaming:
            self._log_system("Cancelando...")

    # ── Log helpers ───────────────────────────────────────────────────────────

    def _log_user(self, text: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup(f"\n[bold #FFB000]◆ {USER_NAME.upper()}[/bold #FFB000]"))
        log.write(Text.from_markup(f"  {text}"))

    def _log_zorro(self, text: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup("\n[bold #00D7FF]◎ ZORRO[/bold #00D7FF]"))
        for line in text.split("\n"):
            if line.strip():
                log.write(Text.from_markup(f"  {line}"))

    def _log_system(self, text: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup(f"[#00D7FF]  ▸ {text}[/#00D7FF]"))

    def _log_info(self, text: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup(f"[dim]  {text}[/dim]"))

    def _log_error(self, text: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup(f"[#FF4444]  ✗ {text}[/#FF4444]"))

    def _log_raw(self, markup: str):
        log = self.query_one(RichLog)
        log.write(Text.from_markup(markup))

    def _set_status(self, text: str):
        self.query_one("#status").update(f"  {text}")

    # ── Ciclo de vida ─────────────────────────────────────────────────────────

    def on_unmount(self):
        """Guardar resumen al salir."""
        if not self._history or not self._memory or not self._cerebro:
            if self._memory:
                self._memory.close()
            return
        try:
            transcript = "\n".join(
                f"USUARIO: {e[0][:200]}\nZORRO: {e[1][:200]}"
                for e in self._history[-6:]
            )
            summary = self._cerebro.chat(
                f"Resume en 2 frases esta sesión entre Emiliano y Zorro:\n\n{transcript}",
                use_history=False,
            )
            self._memory.save_summary(summary)
        except Exception:
            pass
        finally:
            self._memory.close()
