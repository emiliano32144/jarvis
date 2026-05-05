"""
ZORRO - Wake Word Detector
Escucha en background con tiny Whisper (GPU dedicado).
Detecta "zorro" en chunks de 2.5s con fuzzy matching.
"""

import glob
import os
import re
import sys
import threading
import time

import numpy as np
import sounddevice as sd

SAMPLE_RATE      = 16000
CHUNK_DURATION   = 2.5                               # segundos por chunk (más margen)
CHUNK_SAMPLES    = int(SAMPLE_RATE * CHUNK_DURATION)
ENERGY_THRESHOLD = 0.003                             # RMS bajo — micrófonos poco sensibles

# Variantes fonéticas aceptadas como wake word
WAKE_VARIANTS = {"zorro", "sorro", "zoro", "zorró", "sorró"}

_STRIP_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def _fuzzy_match(text: str) -> bool:
    """Retorna True si alguna variante de 'zorro' aparece en el texto."""
    clean = _STRIP_PUNCT.sub("", text.lower())
    words = set(clean.split())
    return bool(words & WAKE_VARIANTS)


def _inject_cuda_paths():
    if sys.platform != "win32":
        return
    for sp in sys.path:
        if "site-packages" not in sp:
            continue
        nvidia_base = os.path.join(sp, "nvidia")
        if not os.path.isdir(nvidia_base):
            continue
        for bin_dir in glob.glob(os.path.join(nvidia_base, "*", "bin")):
            if bin_dir not in os.environ["PATH"]:
                os.environ["PATH"] = bin_dir + os.pathsep + os.environ["PATH"]


class WakeDetector:
    """
    Detector de wake word.
    Corre en hilo daemon; señaliza via threading.Event cuando detecta "Zorro".
    """

    def __init__(self, wake_word: str = "zorro", language: str = "es", debug: bool = True):
        self.wake_word = wake_word.lower()
        self.language  = language
        self.debug     = debug       # imprime transcripciones en tiempo real
        self.device    = "cpu"
        self._model    = None
        self._running  = False
        self._paused   = threading.Event()
        self._paused.set()
        self._detected = threading.Event()
        self._thread   = None
        self._chunk_count = 0

    # ── carga ────────────────────────────────────────────────────────────────

    def load(self):
        _inject_cuda_paths()
        from faster_whisper import WhisperModel
        try:
            self._model = WhisperModel("tiny", device="cuda", compute_type="float16")
            self.device = "cuda"
        except Exception:
            self._model = WhisperModel("tiny", device="cpu", compute_type="int8")
            self.device = "cpu"

    # ── control ───────────────────────────────────────────────────────────────

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def pause(self):
        self._paused.clear()

    def resume(self):
        self._detected.clear()
        self._paused.set()

    def wait_for_wake(self, timeout: float = None) -> bool:
        return self._detected.wait(timeout=timeout)

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _dprint(self, msg: str, end: str = "\n"):
        """Escribe a stderr para que sea visible aunque Rich ocupe stdout."""
        print(msg, end=end, flush=True, file=sys.stderr)

    # ── loop ──────────────────────────────────────────────────────────────────

    def _loop(self):
        while self._running:
            self._paused.wait()
            if not self._running:
                break

            try:
                audio = sd.rec(
                    CHUNK_SAMPLES,
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                    blocking=True,
                ).flatten()
            except Exception as e:
                if self.debug:
                    print(f"\n[WAKE DEBUG] Error de micrófono: {e}", flush=True)
                time.sleep(0.5)
                continue

            self._chunk_count += 1
            rms = float(np.sqrt(np.mean(audio ** 2)))

            if self.debug:
                bar = "#" * min(int(rms * 500), 20)
                self._dprint(f"[WAKE #{self._chunk_count}] RMS={rms:.4f} |{bar:<20}|", end="")

            if rms < ENERGY_THRESHOLD:
                if self.debug:
                    self._dprint("  silencio", end="\n")
                continue

            if self.debug:
                self._dprint("  transcribiendo...", end="\n")

            # Hay energía — transcribir
            try:
                segments, _ = self._model.transcribe(
                    audio,
                    language=self.language,
                    beam_size=1,
                    vad_filter=False,   # desactivado: queremos transcribir todo
                )
                text = " ".join(s.text for s in segments).strip()

                if self.debug:
                    self._dprint(f'  --> "{text}"')

                if _fuzzy_match(text):
                    if self.debug:
                        self._dprint(f'[WAKE] DETECTADO --> "{text}"')
                    self._detected.set()
                    time.sleep(0.5)

            except Exception as e:
                if self.debug:
                    self._dprint(f"[WAKE] Error transcripcion: {e}")
