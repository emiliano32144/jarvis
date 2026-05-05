"""
JARVIS - Oídos: Grabador de Audio
Captura audio del micrófono con detección de silencio por energía RMS
"""

import numpy as np
import sounddevice as sd
import threading
from typing import Optional


SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_DURATION = 0.1        # segundos por chunk
CHUNK_SAMPLES = int(SAMPLE_RATE * CHUNK_DURATION)
SILENCE_THRESHOLD = 0.01    # RMS mínimo para considerar "hay voz"
SILENCE_DURATION = 3.0      # segundos de silencio para parar automáticamente
MAX_DURATION = 30.0         # máximo total de grabación


class AudioRecorder:
    """Graba audio del micrófono con VAD basado en energía RMS"""

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        silence_threshold: float = SILENCE_THRESHOLD,
        silence_duration: float = SILENCE_DURATION,
        max_duration: float = MAX_DURATION,
    ):
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_duration = max_duration
        self._stop_event = threading.Event()

    def record(self, on_status=None) -> Optional[np.ndarray]:
        """
        Graba hasta detectar silencio prolongado o hasta max_duration.
        on_status: callable(str) para actualizar UI durante grabación.
        Retorna numpy array float32 listo para Whisper, o None si falló.
        """
        self._stop_event.clear()
        chunks = []
        silent_chunks = 0
        voice_detected = False
        silence_chunks_needed = int(self.silence_duration / CHUNK_DURATION)
        max_chunks = int(self.max_duration / CHUNK_DURATION)

        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=CHANNELS,
                dtype="float32",
                blocksize=CHUNK_SAMPLES,
            ) as stream:
                for i in range(max_chunks):
                    if self._stop_event.is_set():
                        break

                    chunk, _ = stream.read(CHUNK_SAMPLES)
                    chunk_flat = chunk.flatten()
                    chunks.append(chunk_flat)

                    rms = float(np.sqrt(np.mean(chunk_flat ** 2)))

                    if rms > self.silence_threshold:
                        voice_detected = True
                        silent_chunks = 0
                        if on_status:
                            on_status("voice")
                    else:
                        silent_chunks += 1
                        if on_status:
                            on_status("silence" if voice_detected else "waiting")

                    # Para solo si ya detectó voz y hay suficiente silencio
                    if voice_detected and silent_chunks >= silence_chunks_needed:
                        break

        except sd.PortAudioError as e:
            raise RuntimeError(f"Error de micrófono: {e}")

        if not chunks or not voice_detected:
            return None

        audio = np.concatenate(chunks)
        # Recortar el silencio del final
        trim_samples = int(silence_chunks_needed * CHUNK_SAMPLES * 0.5)
        if len(audio) > trim_samples:
            audio = audio[:-trim_samples]

        return audio

    def stop(self):
        """Para la grabación manualmente (desde otra thread)"""
        self._stop_event.set()

    def list_devices(self) -> list:
        """Lista los micrófonos disponibles"""
        devices = sd.query_devices()
        mics = []
        for i, d in enumerate(devices):
            if d["max_input_channels"] > 0:
                mics.append({"id": i, "name": d["name"]})
        return mics
