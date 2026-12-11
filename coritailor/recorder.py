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


def input_devices(rescan: bool = False):
    """Interfacce audio con ingressi: [{index, name, label, channels, sr, default}].
    rescan=True rilegge l'elenco (per le interfacce collegate ad app gia' aperta)."""
    if sd is None:
        return []
    if rescan:
        try:
            sd._terminate()
            sd._initialize()
        except Exception:  # noqa: BLE001
            pass
    try:
        devs = sd.query_devices()
        apis = sd.query_hostapis()
        default_in = sd.default.device[0] if isinstance(sd.default.device, (list, tuple)) else sd.default.device
    except Exception:  # noqa: BLE001
        return []
    multi_api = len(apis) > 1  # Windows: MME, DirectSound, WASAPI... -> si mostra quale
    out = []
    for i, d in enumerate(devs):
        n = int(d.get("max_input_channels", 0))
        if n <= 0:
            continue
        api = apis[d["hostapi"]]["name"] if multi_api else ""
        label = d["name"] + (f"  ({api})" if api else "")
        out.append(dict(index=i, name=d["name"], api=api, label=label, channels=n,
                        sr=int(d.get("default_samplerate") or INTERNAL_SR), default=(i == default_in)))
    return out


class Recorder:
    """Registra mono da un ingresso a scelta; il risultato e' sempre a 44.1 kHz.
    level() da' il livello di picco recente (0..1)."""

    def __init__(self, sr: int = INTERNAL_SR):
        self.sr = sr
        self.dev_sr = sr
        self.channel = 0
        self._chunks = []
        self._lock = threading.Lock()
        self._stream = None
        self._level = 0.0
        self._frames = 0

    def _cb(self, indata, frames, time_info, status):  # thread audio
        x = indata[:, min(self.channel, indata.shape[1] - 1)].copy()
        with self._lock:
            self._chunks.append(x)
            self._frames += frames
        self._level = max(float(np.max(np.abs(x))) if len(x) else 0.0, self._level * 0.85)

    def start(self, device=None, channel: int = 0):
        """device: indice PortAudio (None = predefinito); channel: ingresso 0-based."""
        if sd is None:
            raise RuntimeError(f"Registrazione non disponibile ({_IMPORT_ERROR}).")
        self._chunks = []
        self._frames = 0
        self._level = 0.0
        info = sd.query_devices(device if device is not None else None, kind=None if device is not None else "input")
        n_ch = max(1, int(info.get("max_input_channels", 1)))
        self.channel = max(0, min(int(channel), n_ch - 1))
        # si apre fino al canale scelto (es. ingresso 5 -> 5 canali) e si tiene solo quello:
        # funziona uguale su Mac (CoreAudio) e Windows, senza mappe di canali
        channels = self.channel + 1
        last = None
        for rate in (int(info.get("default_samplerate") or 0), self.sr, 48000, 44100):
            if not rate:
                continue
            try:
                self._stream = sd.InputStream(device=device, samplerate=rate, channels=channels,
                                              dtype="float32", callback=self._cb, blocksize=1024)
                self.dev_sr = rate
                break
            except Exception as e:  # noqa: BLE001
                last = e
                self._stream = None
        if self._stream is None:
            raise RuntimeError(f"Non riesco ad aprire l'ingresso scelto ({last}).")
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
        data = data.astype(np.float32)
        if self.dev_sr != self.sr and len(data):
            from .audio_io import resample
            data = resample(data, self.dev_sr, self.sr)
        return data

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def level(self) -> float:
        return self._level

    def seconds(self) -> float:
        return self._frames / self.dev_sr
