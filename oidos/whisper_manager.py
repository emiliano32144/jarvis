"""
JARVIS - Oídos: Motor de Transcripción
Usa faster-whisper con CUDA (RTX 4070) para Speech-to-Text
"""

import os
import sys
import glob
import numpy as np
from config.config import WHISPER_MODEL, WHISPER_DEVICE, WHISPER_LANGUAGE


def _inject_cuda_paths():
    """
    Inyecta los directorios bin de nvidia directamente en PATH
    antes de que ctranslate2 intente cargar los DLLs.
    os.add_dll_directory no es suficiente para ctranslate2 en Windows.
    """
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


# Inyectar ANTES de cualquier import de faster_whisper / ctranslate2
_inject_cuda_paths()


class WhisperManager:
    """
    Wrapper de faster-whisper.
    Carga el modelo una sola vez y reutiliza para todas las transcripciones.
    """

    def __init__(
        self,
        model_size: str = WHISPER_MODEL,
        device: str = WHISPER_DEVICE,
        language: str = WHISPER_LANGUAGE,
    ):
        self.model_size = model_size
        self.device = device
        self.language = language
        self._model = None

    def load(self) -> bool:
        """Carga el modelo en GPU. Retorna True si OK."""
        try:
            from faster_whisper import WhisperModel

            compute_type = "float16" if self.device == "cuda" else "int8"
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=compute_type,
            )
            return True

        except Exception:
            # Fallback a CPU con modelo tiny
            try:
                from faster_whisper import WhisperModel

                self._model = WhisperModel("tiny", device="cpu", compute_type="int8")
                self.device = "cpu"
                self.model_size = "tiny"
                return True
            except Exception as e:
                raise RuntimeError(f"No se pudo cargar Whisper: {e}")

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe numpy array float32 (16kHz) a texto."""
        if self._model is None:
            raise RuntimeError("Whisper no está cargado. Llama a load() primero.")

        segments, _ = self._model.transcribe(
            audio,
            language=self.language,
            beam_size=5,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
        )

        return " ".join(seg.text for seg in segments).strip()

    def transcribe_file(self, path: str) -> str:
        """Transcribe un archivo de audio (wav, webm, mp3, etc.) a texto."""
        if self._model is None:
            raise RuntimeError("Whisper no está cargado.")
        segments, _ = self._model.transcribe(
            path,
            language=self.language,
            beam_size=5,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
        )
        return " ".join(seg.text for seg in segments).strip()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    @property
    def info(self) -> dict:
        return {
            "model": self.model_size,
            "device": self.device,
            "language": self.language,
            "loaded": self.loaded,
        }
