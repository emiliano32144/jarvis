"""
ZORRO - Voz: Motor Text-to-Speech
Primario : edge-tts  → es-ES-AlvaroNeural (masculino formal, neural)
Fallback  : pyttsx3  → Microsoft Helena (si no hay internet)
"""

import asyncio
import queue
import re
import threading

VOICE_EDGE = "es-ES-AlvaroNeural"
VOICE_RATE  = "+5%"    # velocidad natural con ligero empuje
VOICE_VOL   = "+10%"

# Límite mínimo de chars para enviar una oración a TTS (evita leer "Ok." solo)
MIN_SENTENCE_CHARS = 8

_STRIP_MD = re.compile(
    r"```.*?```|`[^`]+`|https?://\S+|\*\*|\*|#+\s+|>{1,}",
    flags=re.DOTALL,
)
# Detecta final de oración: punto, cierre de interrogación/exclamación, o newline
_SENTENCE_BOUNDARY = re.compile(r"([^.!?\n]{4,}[.!?\n]+)")


class VozManager:
    """Motor TTS con AlvaroNeural (edge-tts) y fallback a pyttsx3."""

    def __init__(self):
        self.enabled   = True
        self._mode     = None   # "edge" | "sapi"
        self._pygame   = None
        self._sapi     = None

    # ── carga ────────────────────────────────────────────────────────────────

    def load(self) -> bool:
        try:
            import edge_tts   # noqa: F401
            import pygame

            pygame.mixer.pre_init(frequency=24000, size=-16, channels=1, buffer=512)
            pygame.mixer.init()
            self._pygame = pygame
            self._mode   = "edge"
            return True
        except Exception:
            return self._load_sapi()

    def _load_sapi(self) -> bool:
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            engine.setProperty("volume", 0.95)
            for v in engine.getProperty("voices"):
                name  = v.name.lower()
                langs = [str(l).lower() for l in (v.languages or [])]
                if "es" in name or any("es" in l for l in langs):
                    engine.setProperty("voice", v.id)
                    break
            self._sapi = engine
            self._mode = "sapi"
            return True
        except Exception as e:
            raise RuntimeError(f"No se pudo iniciar TTS: {e}")

    # ── speak (bloquea hasta terminar) ───────────────────────────────────────

    def speak(self, text: str):
        if not self.enabled or not text.strip():
            return
        clean = _clean(text)
        if not clean:
            return

        if self._mode == "edge":
            asyncio.run(self._speak_edge(clean))
        elif self._mode == "sapi" and self._sapi:
            self._sapi.say(clean)
            self._sapi.runAndWait()

    def speak_async(self, text: str) -> threading.Thread:
        t = threading.Thread(target=self.speak, args=(text,), daemon=True)
        t.start()
        return t

    # ── sentence speaker (baja latencia) ─────────────────────────────────────

    def sentence_speaker(self) -> "SentenceSpeaker":
        """
        Retorna un SentenceSpeaker listo para usar como context manager.
        Reproduce las oraciones en orden, en paralelo al streaming de texto.
        """
        return SentenceSpeaker(self)

    # ── control ───────────────────────────────────────────────────────────────

    def stop(self):
        if self._mode == "edge" and self._pygame:
            try:
                self._pygame.mixer.music.stop()
            except Exception:
                pass
        elif self._mode == "sapi" and self._sapi:
            try:
                self._sapi.stop()
            except Exception:
                pass

    def toggle(self) -> bool:
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop()
        return self.enabled

    @property
    def loaded(self) -> bool:
        return self._mode is not None

    @property
    def info(self) -> dict:
        return {
            "engine":  "edge-tts AlvaroNeural" if self._mode == "edge" else "Windows SAPI Helena",
            "voice":   VOICE_EDGE if self._mode == "edge" else "Helena",
            "mode":    self._mode,
            "enabled": self.enabled,
        }

    # ── interno ───────────────────────────────────────────────────────────────

    async def _speak_edge(self, text: str):
        import edge_tts
        import io

        buf = io.BytesIO()
        comm = edge_tts.Communicate(text, voice=VOICE_EDGE, rate=VOICE_RATE, volume=VOICE_VOL)

        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                buf.write(chunk["data"])

        buf.seek(0)
        # load() acepta file-like objects en pygame 2.x — sin disco, sin temp files
        self._pygame.mixer.music.load(buf, "mp3")
        self._pygame.mixer.music.play()

        import time
        while self._pygame.mixer.music.get_busy():
            time.sleep(0.04)


class SentenceSpeaker:
    """
    Reproductor de oraciones en cola.
    Uso:
        with voz.sentence_speaker() as sp:
            sp.feed("Hola.")
            sp.feed("¿Cómo estás?")
        # al salir del with, espera a que terminen todas las oraciones
    """

    def __init__(self, voz: VozManager):
        self._voz    = voz
        self._queue  = queue.Queue()
        self._worker = None

    def __enter__(self):
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()
        return self

    def __exit__(self, *_):
        self._queue.put(None)   # sentinel: no hay más oraciones
        if self._worker:
            self._worker.join()

    def feed(self, sentence: str):
        """Encola una oración para reproducción."""
        if sentence and len(sentence.strip()) >= MIN_SENTENCE_CHARS:
            self._queue.put(sentence.strip())

    def _loop(self):
        while True:
            item = self._queue.get()
            if item is None:
                break
            self._voz.speak(item)


# ── helpers públicos ──────────────────────────────────────────────────────────

def extract_sentences(buffer: str) -> tuple[list[str], str]:
    """
    Extrae oraciones completas de un buffer de texto en streaming.
    Retorna (lista_de_oraciones, resto_sin_procesar).
    """
    sentences = []
    pos = 0
    for m in _SENTENCE_BOUNDARY.finditer(buffer):
        sentences.append(m.group())
        pos = m.end()
    return sentences, buffer[pos:]


def _clean(text: str) -> str:
    text = _STRIP_MD.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 700:
        text = text[:700].rsplit(" ", 1)[0] + "..."
    return text
