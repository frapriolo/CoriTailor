"""Registrazione dal microfono (PortAudio tramite sounddevice)."""
from __future__ import annotations

import threading

import numpy as np

from .audio_io import INTERNAL_SR

try:
    import sounddevice as sd  # type: ignore
    _IMPORT_ERROR = None
except Exception as e:  # noqa: BLE001  (libreria mancante o PortAudio assente)
    sd = None
    _IMPORT_ERROR = e


def available():
    """(disponibile, motivo)"""
    if sd is None:
        return False, f"Registrazione non disponibile ({_IMPORT_ERROR})."
    try:
        dev = sd.query_devices(kind="input")
        if not dev:
            return False, "Nessun microfono trovato."
    except Exception as e:  # noqa: BLE001
        return False, f"Nessun microfono disponibile ({e})."
    return True, ""


class Recorder:
    """Registra mono a 44.1 kHz. level() da' il livello di picco recente (0..1)."""

    def __init__(self, sr: int = INTERNAL_SR):
        self.sr = sr
        self._chunks = []
        self._lock = threading.Lock()
        self._stream = None
        self._level = 0.0
        self._frames = 0

    def _cb(self, indata, frames, time_info, status):  # thread audio
        x = indata[:, 0].copy()
        with self._lock:
            self._chunks.append(x)
            self._frames += frames
        self._level = max(float(np.max(np.abs(x))) if len(x) else 0.0, self._level * 0.85)

    def start(self):
        if sd is None:
            raise RuntimeError(f"Registrazione non disponibile ({_IMPORT_ERROR}).")
        self._chunks = []
        self._frames = 0
        self._level = 0.0
        self._stream = sd.InputStream(samplerate=self.sr, channels=1, dtype="float32",
                                      callback=self._cb, blocksize=1024)
        self._stream.start()

    def stop(self) -> np.ndarray:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        with self._lock:
            data = np.concatenate(self._chunks) if self._chunks else np.zeros(0, np.float32)
            self._chunks = []
        return data.astype(np.float32)

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def level(self) -> float:
        return self._level

    def seconds(self) -> float:
        return self._frames / self.sr
