"""
ZORRO - Interfaz HUD Futurista
Full-screen grid layout — paleta cian Stark Industries (#00D7FF)
"""

import psutil
import time
from datetime import datetime
from collections import deque
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from rich.layout import Layout
from rich.align import Align
from rich import box
from config.config import USER_NAME, OLLAMA_MODEL_PRIMARY, HARDWARE


# ── Paleta de colores ──────────────────────────────────────────────────────────
CYAN   = "#00D7FF"   # cian  — color primario HUD Stark
AMBER  = "#FFB000"   # ámbar — texto de usuario
GOLD   = "#FFC840"   # oro   — éxito
RED    = "#FF4444"   # rojo  — errores / grabación
GREEN  = "#00E676"   # verde — confirmaciones
DIM    = "dim white" # texto secundario

BANNER_ART = """\
 ███████╗ ██████╗ ██████╗ ██████╗  ██████╗
 ╚══███╔╝██╔═══██╗██╔══██╗██╔══██╗██╔═══██╗
   ███╔╝ ██║   ██║██████╔╝██████╔╝██║   ██║
  ███╔╝  ██║   ██║██╔══██╗██╔══██╗██║   ██║
 ███████╗╚██████╔╝██║  ██║██║  ██║╚██████╔╝
 ╚══════╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝"""

MAX_CHAT = 300   # entradas máximas en el deque de chat
SIDE_W   = 30    # ancho del panel lateral


# ── Context managers para HUD ─────────────────────────────────────────────────

class _HUDListenContext:
    """En modo HUD actualiza el status bar durante grabación de audio."""

    def __init__(self, ui: "ZorroUI"):
        self._ui = ui

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._ui.set_ready()

    def update(self, panel=None):
        # El estado se actualiza vía set_listening() desde el callback update_status
        pass

    def stop(self):
        pass

    def start(self):
        pass


class _HUDSleepContext:
    """En modo HUD anima el status bar en lugar de mostrar un Live separado."""

    _frames = ["·", "· ·", "· · ·", "· ·"]

    def __init__(self, ui: "ZorroUI"):
        self._ui    = ui
        self._frame = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._ui.set_ready()

    def update(self, renderable=None):
        dot = self._frames[self._frame % len(self._frames)]
        self._frame += 1
        self._ui.set_sleeping(dot)

    def stop(self):
        self._ui.set_status(f"[{CYAN}]◉  Wake word detectado — procesando...[/{CYAN}]")

    def start(self):
        pass  # La próxima llamada a update() reactiva la animación


# ── UI principal ──────────────────────────────────────────────────────────────

class ZorroUI:
    """Interfaz HUD full-screen de ZORRO — paleta cian Stark Industries."""

    def __init__(self):
        self.console    = Console()
        self.start_time = time.time()

        # Info de memoria
        self._mem_active   = False
        self._mem_sessions = 0
        self._mem_messages = 0

        # Estado del HUD
        self._chat_lines   = deque(maxlen=MAX_CHAT)  # (role, text)
        self._current_resp = ""          # chunk en streaming
        self._status_line  = f"[{DIM}]Sistema listo · /help para comandos[/{DIM}]"
        self._hud_live     = None
        self._layout       = None
        self._hud_active   = False

    def set_memory_info(self, active: bool, sessions: int = 0, messages: int = 0):
        self._mem_active   = active
        self._mem_sessions = sessions
        self._mem_messages = messages

    # ── HUD core ──────────────────────────────────────────────────────────────

    def start_hud(self):
        """Inicia el HUD en la pantalla alternativa del terminal (como vim)."""
        self._layout   = self._build_layout()
        self._hud_live = Live(
            self._layout,
            console=self.console,
            refresh_per_second=4,
            screen=True,
        )
        self._hud_live.start(refresh=True)
        self._hud_active = True

    def stop_hud(self):
        if self._hud_live and self._hud_active:
            self._hud_live.stop()
            self._hud_active = False

    def refresh_hud(self):
        if self._hud_active and self._hud_live and self._layout:
            self._update_layout()
            self._hud_live.refresh()

    # ── Input dentro del HUD ──────────────────────────────────────────────────

    def get_input(self) -> str:
        """Pausa el HUD, lee input del usuario y reactiva el HUD."""
        self.stop_hud()
        try:
            text = self.console.input(f"[{AMBER}]◆ [{USER_NAME}]:[/{AMBER}] ")
        finally:
            self.start_hud()
        return text

    # ── Chat streaming ────────────────────────────────────────────────────────

    def stream_chunk(self, chunk: str):
        self._current_resp += chunk
        self.refresh_hud()

    def finalize_response(self):
        if self._current_resp.strip():
            self._chat_lines.append(("zorro", self._current_resp))
        self._current_resp = ""
        self.set_ready()

    def add_user_line(self, text: str):
        self._chat_lines.append(("user", text))
        self.refresh_hud()

    def add_info_line(self, text: str):
        self._chat_lines.append(("info", text))
        self.refresh_hud()

    def add_warning_line(self, text: str):
        self._chat_lines.append(("warning", text))
        self.refresh_hud()

    def add_error_line(self, text: str):
        self._chat_lines.append(("error", text))
        self.refresh_hud()

    def clear_chat(self):
        self._chat_lines.clear()
        self._current_resp = ""
        self.refresh_hud()

    # ── Status bar ────────────────────────────────────────────────────────────

    def set_status(self, msg: str):
        self._status_line = msg
        self.refresh_hud()

    def set_thinking(self):
        self._status_line = f"[{CYAN}]⟳  PROCESANDO...[/{CYAN}]"
        self.refresh_hud()

    def set_listening(self, state: str = "waiting"):
        if state == "voice":
            self._status_line = f"[{RED}]◉  GRABANDO — te escucho...[/{RED}]"
        elif state == "silence":
            self._status_line = f"[{AMBER}]◎  Silencio... parando pronto[/{AMBER}]"
        else:
            self._status_line = f"[{DIM}]○  Esperando que empieces a hablar...[/{DIM}]"
        self.refresh_hud()

    def set_sleeping(self, dots: str = "·"):
        self._status_line = (
            f'[{DIM}]◎  En espera — di [/{DIM}][{CYAN}]"Zorro..."[/{CYAN}]'
            f'[{DIM}] para activar   {dots}[/{DIM}]'
        )
        self.refresh_hud()

    def set_ready(self):
        self._status_line = f"[{DIM}]Sistema listo · /help para comandos[/{DIM}]"
        self.refresh_hud()

    # ── Banner (antes de arrancar el HUD) ─────────────────────────────────────

    def print_banner(self):
        self.console.clear()
        banner   = Text(BANNER_ART, style=f"bold {CYAN}", justify="center")
        subtitle = Text(
            "  SISTEMA DE INTELIGENCIA ARTIFICIAL PERSONAL  ",
            style=f"bold {AMBER}",
            justify="center",
        )
        version  = Text(
            f"  v2.0 · Usuario: {USER_NAME} · Modelo: {OLLAMA_MODEL_PRIMARY}  ",
            style=DIM,
            justify="center",
        )
        self.console.print()
        self.console.print(Align.center(banner))
        self.console.print(Align.center(subtitle))
        self.console.print(Align.center(version))
        self.console.print()
        self._print_divider()

    # ── Layout builder ────────────────────────────────────────────────────────

    def _build_layout(self) -> Layout:
        layout = Layout(name="root")
        layout.split_column(
            Layout(name="header", size=9),
            Layout(name="main",   ratio=1),
            Layout(name="footer", size=3),
        )
        layout["main"].split_row(
            Layout(name="side", size=SIDE_W),
            Layout(name="body", ratio=1),
        )
        self._update_layout(layout)
        return layout

    def _update_layout(self, layout: Layout = None):
        tgt = layout or self._layout
        if tgt is None:
            return
        tgt["header"].update(self._make_header())
        tgt["side"].update(self._make_side())
        tgt["body"].update(self._make_body())
        tgt["footer"].update(self._make_footer())

    # ── Paneles individuales ──────────────────────────────────────────────────

    def _make_header(self) -> Panel:
        banner   = Text(BANNER_ART, style=f"bold {CYAN}", justify="center")
        subtitle = Text(
            f"SISTEMA DE INTELIGENCIA ARTIFICIAL  ·  {USER_NAME}  ·  {OLLAMA_MODEL_PRIMARY}",
            style=f"bold {AMBER}",
            justify="center",
        )
        content = Text.assemble(banner, "\n", subtitle)
        return Panel(content, border_style=CYAN, padding=(0, 1))

    def _make_side(self) -> Panel:
        cpu     = psutil.cpu_percent(interval=None)
        mem     = psutil.virtual_memory()
        ram_use = mem.used  / (1024 ** 3)
        ram_tot = mem.total / (1024 ** 3)

        t = Table(box=box.SIMPLE, show_header=False, padding=(0, 1),
                  style=DIM, expand=True)
        t.add_column(style=CYAN, width=8)
        t.add_column(style="white")

        cpu_bar = self._make_bar(cpu, 100)
        ram_bar = self._make_bar((ram_use / ram_tot) * 100, 100)

        t.add_row("CPU",    f"{cpu_bar} {cpu:.0f}%")
        t.add_row("RAM",    f"{ram_bar} {ram_use:.1f}/{ram_tot:.0f}G")
        t.add_row("GPU",    HARDWARE["gpu"])
        t.add_row("VRAM",   f"{HARDWARE['gpu_vram_gb']}GB")
        t.add_row("UPTIME", self._uptime())
        t.add_row("HORA",   datetime.now().strftime("%H:%M:%S"))
        t.add_row("", "")

        if self._mem_active:
            mem_val = f"[{GREEN}]ACTIVA[/{GREEN}]\n[{CYAN}]{self._mem_messages} msgs[/{CYAN}]"
        else:
            mem_val = f"[{DIM}]inactiva[/{DIM}]"
        t.add_row("MEMORIA", mem_val)

        return Panel(t, title=f"[{CYAN}]▸ SISTEMA[/{CYAN}]",
                     border_style=CYAN, padding=(0, 0))

    def _make_body(self) -> Panel:
        """Panel de chat con selección inteligente de mensajes por altura."""
        # Espacio disponible aproximado para el cuerpo
        terminal_h = self.console.height or 40
        terminal_w = max(40, (self.console.width or 120) - SIDE_W - 6)
        avail_h    = max(6, terminal_h - 9 - 3 - 4)  # header, footer, bordes

        # Construir lista de entradas (chat + stream actual)
        entries = list(self._chat_lines)
        if self._current_resp:
            entries.append(("stream", self._current_resp))

        # Seleccionar las entradas más recientes que quepan
        selected = []
        used = 0
        for role, text in reversed(entries):
            header_lines  = 1
            wrap_lines    = max(1, len(text) // max(1, terminal_w - 4) + text.count("\n") + 1)
            entry_lines   = header_lines + wrap_lines + 1  # +1 blank
            if used + entry_lines > avail_h and selected:
                break
            selected.insert(0, (role, text))
            used += entry_lines

        # Renderizar
        lines = Text()
        for role, text in selected:
            if role == "user":
                lines.append(f"◆ {USER_NAME.upper()}\n", style=f"bold {AMBER}")
                lines.append(f"  {text}\n\n", style="white")
            elif role in ("zorro", "stream"):
                lines.append("◎ ZORRO\n", style=f"bold {CYAN}")
                lines.append(f"  {text}", style="white")
                if role == "stream":
                    lines.append("▌", style=f"blink {CYAN}")
                lines.append("\n\n")
            elif role == "info":
                lines.append(f"  ▸ {text}\n", style=CYAN)
            elif role == "warning":
                lines.append(f"  ⚠ {text}\n", style=AMBER)
            elif role == "error":
                lines.append(f"  ✗ {text}\n", style=RED)

        return Panel(lines, title=f"[{CYAN}]▸ CONVERSACIÓN[/{CYAN}]",
                     border_style=CYAN, padding=(0, 1))

    def _make_footer(self) -> Panel:
        status = Text.from_markup(self._status_line)
        return Panel(status, border_style=CYAN, padding=(0, 1))

    # ── Compatibilidad con main.py ────────────────────────────────────────────

    def print_info(self, message: str):
        if self._hud_active:
            self.add_info_line(message)
        else:
            self.console.print(f"[{CYAN}]▸[/{CYAN}] {message}")

    def print_success(self, message: str):
        if self._hud_active:
            self.add_info_line(f"✓ {message}")
        else:
            self.console.print(f"[{GOLD}]✓[/{GOLD}] {message}")

    def print_error(self, message: str):
        if self._hud_active:
            self.add_error_line(message)
        else:
            self.console.print(Panel(
                f"[{RED}]{message}[/{RED}]",
                border_style=RED,
                title=f"[{RED}]ERROR[/{RED}]",
            ))

    def print_warning(self, message: str):
        if self._hud_active:
            self.add_warning_line(message)
        else:
            self.console.print(f"[{AMBER}]⚠[/{AMBER}]  {message}")

    def print_separator(self, label: str = ""):
        if self._hud_active:
            if label:
                self.add_info_line(f"── {label.upper()} ──")
        else:
            width = self.console.width or 80
            if label:
                label_text = f" {label.upper()} "
                side = (width - len(label_text) - 2) // 2
                line = (
                    f"[{DIM}]{'─' * side}[/{DIM}]"
                    f"[{CYAN}]{label_text}[/{CYAN}]"
                    f"[{DIM}]{'─' * side}[/{DIM}]"
                )
            else:
                line = f"[{DIM}]{'─' * (width - 2)}[/{DIM}]"
            self.console.print(line)

    def print_thinking(self):
        if self._hud_active:
            self.set_thinking()
        else:
            with Progress(
                SpinnerColumn(spinner_name="dots9", style=CYAN),
                TextColumn(f"[{CYAN}]⟳  PROCESANDO...[/{CYAN}]"),
                transient=True,
                console=self.console,
            ) as progress:
                progress.add_task("thinking", total=None)
                time.sleep(0.5)

    def print_system_status(self):
        """Panel de sistema — usado antes de arrancar el HUD o con /status."""
        cpu     = psutil.cpu_percent(interval=0.5)
        mem     = psutil.virtual_memory()
        ram_use = mem.used  / (1024 ** 3)
        ram_tot = mem.total / (1024 ** 3)

        t = Table(box=box.SIMPLE, show_header=False, padding=(0, 2), style=DIM)
        t.add_column(style=CYAN, width=14)
        t.add_column(style="white", width=32)

        t.add_row("CPU",    f"{self._make_bar(cpu, 100)} {cpu:.0f}%")
        t.add_row("RAM",    f"{self._make_bar((ram_use/ram_tot)*100, 100)} {ram_use:.1f}/{ram_tot:.0f}GB")
        t.add_row("GPU",    f"{HARDWARE['gpu']} · {HARDWARE['gpu_vram_gb']}GB VRAM")
        t.add_row("UPTIME", self._uptime())
        t.add_row("HORA",   datetime.now().strftime("%H:%M:%S"))

        if self._mem_active:
            mem_val = (
                f"[{GREEN}]ACTIVA[/{GREEN}]"
                f"  [{CYAN}]{self._mem_messages} msgs[/{CYAN}]"
            )
        else:
            mem_val = f"[{DIM}]inactiva[/{DIM}]"
        t.add_row("MEMORIA", mem_val)

        self.console.print(Panel(t, title=f"[{CYAN}]▸ SISTEMA[/{CYAN}]",
                                 border_style=CYAN, padding=(0, 1)))

    def print_help(self):
        commands = [
            ("siempre",  "Modo siempre-activo · di 'Zorro...' para activar"),
            ("listen",   "Activar micrófono una vez"),
            ("voz",      "Activar/desactivar respuesta en voz alta"),
            ("gpu",      "VRAM usada · verificar si Ollama usa GPU"),
            ("status",   "Refrescar estado del sistema en el panel"),
            ("filo",     "Info sobre proyecto Filo"),
            ("goty",     "Info sobre proyecto GOTY"),
            ("clear",    "Limpiar la conversación del HUD"),
            ("historia", "Ver historial de esta sesión"),
            ("help",     "Ver esta ayuda"),
            ("exit",     "Salir de ZORRO"),
        ]
        if self._hud_active:
            self.add_info_line("── COMANDOS DISPONIBLES ──")
            for cmd, desc in commands:
                self.add_info_line(f"/{cmd}  —  {desc}")
            return

        t = Table(box=box.SIMPLE, show_header=True,
                  header_style=f"bold {CYAN}", border_style=DIM)
        t.add_column("Comando", style=CYAN, width=12)
        t.add_column("Descripción", style="white")
        for cmd, desc in commands:
            t.add_row(f"/{cmd}", desc)
        self.console.print(Panel(t, title=f"[{CYAN}]▸ COMANDOS[/{CYAN}]",
                                 border_style=CYAN, padding=(0, 1)))

    def print_prompt_input(self) -> str:
        if self._hud_active:
            return self.get_input()
        self.console.print()
        return self.console.input(f"[{AMBER}]◆ [{USER_NAME}]:[/{AMBER}] ")

    def print_listen_start(self):
        if self._hud_active:
            self.set_status(f"[{RED}]◉  MICROFONO ACTIVO — HABLA AHORA[/{RED}]")
        else:
            self.console.print()
            self.console.print(Panel(
                f"[{RED}]◉  MICROFONO ACTIVO — HABLA AHORA[/{RED}]\n"
                f"[{DIM}]   Haz una pausa para terminar · Ctrl+C para cancelar[/{DIM}]",
                border_style=RED, padding=(0, 2),
            ))

    def print_listening(self):
        if self._hud_active:
            self.set_status(f"[{RED}]◉ ESCUCHANDO...[/{RED}] (Ctrl+C para cancelar)")
        else:
            self.console.print(f"[{RED}]◉ ESCUCHANDO...[/{RED}] (Ctrl+C para cancelar)")

    def live_listening(self):
        """Context manager para grabación — HUD-aware."""
        if self._hud_active:
            return _HUDListenContext(self)
        return Live(
            self._listening_panel("waiting"),
            console=self.console,
            refresh_per_second=8,
            transient=True,
        )

    def live_sleeping(self):
        """Animación de espera para wake word — HUD-aware."""
        if self._hud_active:
            ctx = _HUDSleepContext(self)
            return ctx, lambda: None   # live.update(None) → ctx.update(None) → animates status bar
        frames = ["·", "· ·", "· · ·", "· ·"]
        state  = {"i": 0}

        def get_panel():
            dot = frames[state["i"] % len(frames)]
            state["i"] += 1
            return Panel(
                Text.assemble(
                    ("  ◎  ZORRO en espera", DIM),
                    (f"   {dot}\n", DIM),
                    ("  Di ", DIM),
                    ('"Zorro..." ', CYAN),
                    ("para activar", DIM),
                    ("\n  Ctrl+C → modo teclado", DIM),
                ),
                border_style=CYAN, padding=(0, 2),
            )

        return Live(get_panel(), console=self.console,
                    refresh_per_second=2, transient=False), get_panel

    def listening_panel(self, state: str) -> Panel:
        return self._listening_panel(state)

    def _listening_panel(self, state: str) -> Panel:
        if state == "voice":
            icon, label = f"[{RED}]◉[/{RED}]", f"[{RED}]GRABANDO — te escucho...[/{RED}]"
            bar, border = f"[{RED}]{'█' * 14}[/{RED}]", RED
        elif state == "silence":
            icon  = f"[{AMBER}]◎[/{AMBER}]"
            label = f"[{AMBER}]Silencio... parando pronto[/{AMBER}]"
            bar, border = f"[{AMBER}]{'▒' * 7}{'░' * 7}[/{AMBER}]", AMBER
        else:
            icon  = f"[{DIM}]○[/{DIM}]"
            label = f"[{DIM}]Esperando que empieces a hablar...[/{DIM}]"
            bar, border = f"[{DIM}]{'░' * 14}[/{DIM}]", DIM

        text = Text.assemble(
            (f"  {icon}  ", ""),
            (label + "\n", ""),
            (f"  {bar}\n", ""),
            ("  Haz una pausa para terminar · Ctrl+C para cancelar", DIM),
        )
        return Panel(text, title=f"[{RED}]▸ OÍDOS ACTIVOS[/{RED}]",
                     border_style=border, padding=(0, 2))

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _make_bar(self, value: float, total: float, width: int = 10) -> str:
        filled = int((value / total) * width)
        bar    = "█" * filled + "░" * (width - filled)
        color  = GREEN if value < 70 else AMBER if value < 90 else RED
        return f"[{color}]{bar}[/{color}]"

    def _uptime(self) -> str:
        elapsed = int(time.time() - self.start_time)
        h, r = divmod(elapsed, 3600)
        m, s = divmod(r, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _print_divider(self):
        width = self.console.width or 80
        self.console.print(f"[{CYAN}]{'═' * (width - 2)}[/{CYAN}]")
