#!/usr/bin/env python3
"""
ZORRO - Main Entry Point
Ejecuta: python main.py           (modo teclado)
         python main.py --siempre (modo siempre-activo con wake word)
"""

import sys
import time
import os
import threading
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).parent))

from cerebro.llm_engine import Cerebro
from interfaz.tui import ZorroUI
from config.config import OLLAMA_HOST, OLLAMA_MODEL_PRIMARY, DEBUG, USER_NAME


class ZorroApp:

    def __init__(self):
        self.ui = ZorroUI()
        self.cerebro = None
        self.running = True
        self.conversation_history = []
        self._whisper       = None
        self._recorder      = None
        self._oidos_ready   = False
        self._voz           = None
        self._voz_ready     = False
        self._wake          = None
        self._wake_ready    = False
        self._memory        = None
        self._memory_ready  = False

    # ─── INIT ─────────────────────────────────────────────────────────────────

    def init_cerebro(self) -> bool:
        self.ui.print_info(f"Inicializando Cerebro — {OLLAMA_HOST}...")
        try:
            self.cerebro = Cerebro(host=OLLAMA_HOST, model=OLLAMA_MODEL_PRIMARY)
            status = self.cerebro.get_status()
            if not status["connected"]:
                self.ui.print_error(
                    "No se puede conectar a Ollama.\n"
                    "1. Abre otra terminal\n"
                    "2. Ejecuta: ollama serve\n"
                    "3. Vuelve a iniciar ZORRO"
                )
                return False
            self.ui.print_success(f"Cerebro activo · Modelo: {OLLAMA_MODEL_PRIMARY}")
            if status["available_models"]:
                self.ui.print_info(f"Modelos disponibles: {', '.join(status['available_models'][:4])}")
            return True
        except Exception as e:
            self.ui.print_error(f"Error: {e}")
            return False

    def init_oidos(self) -> bool:
        self.ui.print_info("Cargando OÍDOS (Whisper base)...")
        try:
            from oidos.whisper_manager import WhisperManager
            from oidos.recorder import AudioRecorder

            self._whisper  = WhisperManager()
            self._whisper.load()
            self._recorder = AudioRecorder()
            self._oidos_ready = True

            self.ui.print_success(
                f"OÍDOS activos · Whisper {self._whisper.model_size} en {self._whisper.device.upper()}"
            )
            return True
        except ImportError:
            self.ui.print_warning("faster-whisper o sounddevice no instalado. Arrancando sin OÍDOS.")
            return False
        except Exception as e:
            self.ui.print_warning(f"OÍDOS no disponible: {e}")
            return False

    def init_voz(self) -> bool:
        self.ui.print_info("Cargando VOZ (AlvaroNeural)...")
        try:
            from voz.tts_manager import VozManager

            self._voz = VozManager()
            self._voz.load()
            self._voz_ready = True

            self.ui.print_success(f"VOZ activa · {self._voz.info['engine']}")
            return True
        except ImportError:
            self.ui.print_warning("pyttsx3 no instalado. Arrancando sin VOZ.")
            return False
        except Exception as e:
            self.ui.print_warning(f"VOZ no disponible: {e}")
            return False

    def init_memory(self) -> bool:
        try:
            from memoria.memory_manager import MemoryManager
            self._memory = MemoryManager()
            self._memory.load()
            self._memory_ready = True
            total = self._memory.total_messages()
            self.ui.print_success(f"Memoria activa · {total} mensajes históricos en SQLite")
            self.ui.set_memory_info(active=True, messages=total)
            return True
        except Exception as e:
            self.ui.print_warning(f"Memoria no disponible: {e}")
            return False

    def _load_memory_context(self):
        """
        Al arrancar: recupera resumen de la sesión anterior.
        Si no hay resumen guardado pero sí mensajes, genera uno con el LLM.
        """
        if not self._memory_ready or not self.cerebro:
            return

        summary = self._memory.get_last_session_summary()

        if not summary:
            # Intentar generar resumen desde mensajes anteriores
            prev_msgs = self._memory.get_last_session_messages(limit=12)
            if prev_msgs:
                self.ui.print_info("Generando resumen de sesión anterior...")
                try:
                    transcript = "\n".join(
                        f"{m['role'].upper()}: {m['content'][:200]}" for m in prev_msgs
                    )
                    prompt = (
                        f"Resume en 2-3 frases esta conversación anterior entre Emiliano y Zorro.\n"
                        f"Sé conciso, menciona los temas clave.\n\n{transcript}"
                    )
                    summary = self.cerebro.chat(prompt, use_history=False)
                    self._memory.save_summary(summary)
                    self.ui.print_success(f"Contexto previo: {summary[:120]}...")
                except Exception:
                    pass

        if summary:
            self.cerebro.set_memory_context(summary=summary)

    def init_wake(self) -> bool:
        self.ui.print_info("Cargando WAKE WORD (tiny Whisper)...")
        try:
            from oidos.wake_detector import WakeDetector

            self._wake = WakeDetector(wake_word="zorro", language="es")
            self._wake.load()
            self._wake_ready = True

            self.ui.print_success(
                f"Wake word activa · 'Zorro' detectado via Whisper tiny en {self._wake.device.upper()}"
            )
            return True
        except Exception as e:
            self.ui.print_warning(f"Wake word no disponible: {e}")
            return False

    def _init_all(self):
        """Carga todos los módulos disponibles."""
        self.init_memory()

        try:
            import faster_whisper, sounddevice
            self.init_oidos()
        except ImportError:
            pass

        try:
            import pyttsx3
            self.init_voz()
        except ImportError:
            pass

    # ─── BEEP ─────────────────────────────────────────────────────────────────

    def _beep(self):
        """Beep corto de activación (built-in Windows, sin dependencias)."""
        try:
            import winsound
            winsound.Beep(880, 180)   # 880Hz, 180ms — tono agudo y corto
        except Exception:
            pass   # no crítico

    # ─── COMANDOS ─────────────────────────────────────────────────────────────

    def handle_command(self, user_input: str) -> bool:
        cmd = user_input.lower().strip().lstrip("/")

        if cmd in ("exit", "salir", "quit"):
            self.ui.stop_hud()
            self.ui.print_separator("Hasta pronto")
            self.ui.print_info(f"Hasta luego, {USER_NAME}. ZORRO se desactiva.")
            if self._voz_ready:
                self._voz.speak(f"Hasta luego, {USER_NAME}. Desactivando sistemas.")
            self.running = False
            return True

        if cmd == "status":
            self.ui.print_separator("Sistema")
            self.ui.print_system_status()
            return True

        if cmd == "help":
            self.ui.print_help()
            return True

        if cmd == "clear":
            if self.ui._hud_active:
                self.ui.clear_chat()
            else:
                os.system("cls" if os.name == "nt" else "clear")
            return True

        if cmd in ("listen", "escuchar"):
            self._handle_listen()
            return True

        if cmd in ("siempre", "always", "wakeword"):
            self._enter_always_on()
            return True

        if cmd in ("voz", "voice", "tts"):
            self._toggle_voz()
            return True

        if cmd in ("gpu", "vram"):
            self._check_gpu()
            return True

        if cmd == "historia":
            if not self.conversation_history:
                self.ui.print_info("No hay historial aún en esta sesión.")
            else:
                self.ui.print_separator("Historial")
                for i, entry in enumerate(self.conversation_history[-5:], 1):
                    self.ui.print_info(f"[{i}] Tú: {entry['user'][:80]}...")
            return True

        if cmd == "filo":
            self.ui.print_info(
                "FILO — SaaS de booking para barbershops\n"
                "Stack: Supastarter · Supabase · Stripe · Resend"
            )
            return True

        if cmd == "goty":
            self.ui.print_info(
                "GOTY — Sistema multi-agente de IA\n"
                "Generador autónomo de productos PDF con presupuesto controlado"
            )
            return True

        return False

    def _check_gpu(self):
        """Muestra uso de VRAM y si Ollama está usando GPU."""
        import requests, json
        self.ui.print_separator("GPU / VRAM")

        # Ollama process info
        try:
            r = requests.get(f"{OLLAMA_HOST}/api/ps", timeout=5)
            data = r.json()
            models = data.get("models", [])
            if models:
                for m in models:
                    name   = m.get("name", "?")
                    size   = m.get("size", 0) / 1e9
                    vram   = m.get("size_vram", 0) / 1e9
                    gpu_pct = (vram / size * 100) if size > 0 else 0
                    gpu_ok  = vram > 0
                    status  = "GPU" if gpu_ok else "CPU (sin VRAM!)"
                    self.ui.print_info(
                        f"Modelo: {name}\n"
                        f"  Tamaño total : {size:.1f} GB\n"
                        f"  En VRAM      : {vram:.1f} GB ({gpu_pct:.0f}%) → {status}"
                    )
                    if not gpu_ok:
                        self.ui.print_warning(
                            "Ollama usa CPU. Posibles causas:\n"
                            "  · Modelo demasiado grande para 8GB VRAM\n"
                            "  · Prueba: ollama pull qwen2.5:7b (si usas variante grande)"
                        )
            else:
                self.ui.print_info("No hay modelos activos en Ollama ahora mismo.")
        except Exception as e:
            self.ui.print_warning(f"No se pudo consultar Ollama: {e}")

        # VRAM global via psutil / nvidia-smi
        try:
            import subprocess
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                parts = [p.strip() for p in result.stdout.strip().split(",")]
                if len(parts) == 4:
                    name, used, total, util = parts
                    self.ui.print_info(
                        f"GPU: {name}\n"
                        f"  VRAM usada : {int(used):,} / {int(total):,} MB\n"
                        f"  Utilización: {util}%"
                    )
        except Exception:
            pass

    def _toggle_voz(self):
        if not self._voz_ready:
            self.ui.print_warning("VOZ no está activa.")
            return
        enabled = self._voz.toggle()
        estado = "ACTIVADA" if enabled else "DESACTIVADA"
        self.ui.print_success(f"VOZ {estado}")
        if enabled:
            self._voz.speak("Sistemas de voz activados.")

    # ─── GRABACIÓN ────────────────────────────────────────────────────────────

    def _record_and_respond(self) -> bool:
        """
        Graba audio, transcribe y procesa la query.
        Retorna True si hubo una interacción completa, False si se canceló.
        """
        current_state = {"value": "waiting"}

        def update_status(state: str):
            current_state["value"] = state
            if self.ui._hud_active:
                self.ui.set_listening(state)

        audio = None
        self.ui.print_listen_start()

        try:
            with self.ui.live_listening() as live:
                def record_thread():
                    nonlocal audio
                    try:
                        audio = self._recorder.record(on_status=update_status)
                    except Exception:
                        update_status("error")

                t = threading.Thread(target=record_thread, daemon=True)
                t.start()

                while t.is_alive():
                    live.update(self.ui.listening_panel(current_state["value"]))
                    time.sleep(0.12)

                t.join(timeout=35)

        except KeyboardInterrupt:
            if self._recorder:
                self._recorder.stop()
            self.ui.print_warning("Grabación cancelada.")
            return False

        if audio is None or len(audio) == 0:
            self.ui.print_warning("No se detectó voz.")
            return False

        self.ui.print_info("Transcribiendo...")
        try:
            text = self._whisper.transcribe(audio)
        except Exception as e:
            self.ui.print_error(f"Error al transcribir: {e}")
            return False

        if not text.strip():
            self.ui.print_warning("No se entendió nada.")
            return False

        # Limpiar "zorro" del inicio si viene de wake word
        clean_text = text.strip()
        import re
        clean_text = re.sub(r"(?i)^zorro[,.]?\s*", "", clean_text).strip()
        if not clean_text:
            return False

        self.ui.print_success(f"Escuché: {clean_text}")
        self.process_query(clean_text)
        return True

    def _handle_listen(self):
        """Comando /listen manual."""
        if not self._oidos_ready:
            self.ui.print_warning("OÍDOS no están activos.")
            return
        self._record_and_respond()

    # ─── MODO SIEMPRE-ACTIVO ──────────────────────────────────────────────────

    def _enter_always_on(self):
        """Entra en modo siempre-activo con wake word desde el loop de teclado."""
        if not self._oidos_ready:
            self.ui.print_warning(
                "OÍDOS no están activos. Necesitas faster-whisper y sounddevice."
            )
            return

        if not self._wake_ready:
            self.ui.print_info("Cargando Wake Word detector...")
            if not self.init_wake():
                self.ui.print_warning("No se pudo cargar el wake word detector.")
                return

        self.ui.print_separator("Modo Siempre-Activo")
        self.ui.print_info('Di "Zorro..." para activar · Ctrl+C para volver al modo teclado')
        self._run_always_on_loop()

    def _run_always_on_loop(self):
        """Loop de wake word. Ctrl+C sale de este modo (no cierra ZORRO)."""
        if not self._wake_ready:
            return

        self._wake.start()

        live_ctx, get_panel = self.ui.live_sleeping()

        try:
            with live_ctx as live:
                while self.running:
                    self._wake.resume()

                    # Esperar wake word o Ctrl+C
                    detected = False
                    while self.running:
                        detected = self._wake.wait_for_wake(timeout=0.4)
                        live.update(get_panel())
                        if detected:
                            break

                    if not detected or not self.running:
                        break

                    # Wake word detectado
                    live.stop()   # oculta el panel de espera

                    self._wake.pause()
                    time.sleep(1.6)  # espera a que el chunk actual del detector termine

                    self._beep()

                    if self._oidos_ready:
                        self._record_and_respond()

                    # Pequeña pausa antes de volver a escuchar
                    time.sleep(0.5)

                    # Reinicia el Live
                    live_ctx, get_panel = self.ui.live_sleeping()
                    live.start()

        except KeyboardInterrupt:
            pass
        finally:
            self._wake.pause()

        self.ui.print_separator("Modo Teclado")
        self.ui.print_info("Volviste al modo teclado. /siempre para reactivar el wake word.")

    # ─── QUERY ────────────────────────────────────────────────────────────────

    def process_query(self, query: str):
        if not self.cerebro:
            self.ui.print_error("Cerebro no inicializado")
            return

        if self.ui._hud_active:
            self.ui.add_user_line(query)
            self.ui.set_thinking()
        else:
            self.ui.print_thinking()
            self.ui.print_separator("ZORRO")

        use_voice = self._voz_ready and self._voz.enabled

        try:
            if use_voice:
                from voz.tts_manager import extract_sentences
                self._stream_with_voice(query, extract_sentences)
            else:
                self._stream_text_only(query)
        except Exception as e:
            self.ui.print_error(f"Error procesando consulta: {e}")

    def _stream_text_only(self, query: str):
        response_text = ""
        for chunk in self.cerebro.stream_chat(query):
            if self.ui._hud_active:
                self.ui.stream_chunk(chunk)
            else:
                print(chunk, end="", flush=True)
            response_text += chunk

        if self.ui._hud_active:
            self.ui.finalize_response()
        else:
            print("\n")
        self._save_to_history(query, response_text)

    def _stream_with_voice(self, query: str, extract_sentences):
        response_text = ""
        buffer = ""

        with self._voz.sentence_speaker() as speaker:
            for chunk in self.cerebro.stream_chat(query):
                if self.ui._hud_active:
                    self.ui.stream_chunk(chunk)
                else:
                    print(chunk, end="", flush=True)
                response_text += chunk
                buffer += chunk

                sentences, buffer = extract_sentences(buffer)
                for sentence in sentences:
                    speaker.feed(sentence)

            if buffer.strip():
                speaker.feed(buffer)

        if self.ui._hud_active:
            self.ui.finalize_response()
        else:
            print("\n")
        self._save_to_history(query, response_text)

    def _save_to_history(self, query: str, response: str):
        self.conversation_history.append({
            "user": query,
            "assistant": response,
            "timestamp": time.time(),
        })
        if self._memory_ready:
            self._memory.save_turn(query, response)

    # ─── RUN ──────────────────────────────────────────────────────────────────

    def run(self) -> int:
        from interfaz.hud_app import ZorroHUD

        # ── Boot sequence en terminal normal ──────────────────────────────────
        self.ui.print_banner()
        time.sleep(0.4)

        if not self.init_cerebro():
            return 1

        self._init_all()
        self._load_memory_context()

        self.ui.print_separator("Listo")
        time.sleep(0.2)

        # ── Arrancar HUD Textual ──────────────────────────────────────────────
        hud = ZorroHUD(
            cerebro     = self.cerebro,
            memory      = self._memory      if self._memory_ready  else None,
            voz         = self._voz         if self._voz_ready     else None,
            recorder    = self._recorder    if self._oidos_ready   else None,
            whisper     = self._whisper     if self._oidos_ready   else None,
            oidos_ready = self._oidos_ready,
            voz_ready   = self._voz_ready,
        )
        hud.run()   # bloquea hasta que el usuario sale con /exit o Ctrl+C
        return 0


def main():
    app = ZorroApp()
    return app.run()   # ZorroHUD.on_unmount() guarda el resumen al salir


if __name__ == "__main__":
    sys.exit(main())
