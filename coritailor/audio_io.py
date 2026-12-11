"""Lettura e scrittura audio. Internamente si lavora sempre a 44.1 kHz."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from math import gcd

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

INTERNAL_SR = 44100

_SUBTYPES = {
    ".wav": "PCM_24",
    ".flac": "PCM_24",
    ".aif": "PCM_24",
    ".aiff": "PCM_24",
}


def resample(x: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    """Ricampiona lungo l'asse 0 (mono o multicanale)."""
    if sr_from == sr_to:
        return x
    g = gcd(int(sr_from), int(sr_to))
    return resample_poly(x, sr_to // g, sr_from // g, axis=0).astype(np.float32)


def _read_any(path: str):
    try:
        return sf.read(path, dtype="float32", always_2d=True)
    except Exception as first_err:  # formato non gestito da libsndfile (es. m4a)
        if sys.platform == "darwin" and shutil.which("afconvert"):
            with tempfile.TemporaryDirectory() as td:
                tmp = os.path.join(td, "in.wav")
                r = subprocess.run(
                    ["afconvert", "-f", "WAVE", "-d", "LEI16", path, tmp],
                    capture_output=True,
                )
                if r.returncode == 0:
                    return sf.read(tmp, dtype="float32", always_2d=True)
        try:  # Windows (e non solo): decoder di Qt (FFmpeg incluso) per m4a, aac, mp3...
            return _qt_decode(path)
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(f"Impossibile leggere il file audio: {first_err}") from first_err


def _qt_decode(path: str, timeout_ms: int = 120000):
    from PySide6.QtCore import QCoreApplication, QEventLoop, QThread, QTimer, QUrl
    from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication([])
    elif QThread.currentThread() is not app.thread():
        raise RuntimeError("decoder Qt solo nel thread principale")
    sr = INTERNAL_SR
    dec = QAudioDecoder()
    fmt = QAudioFormat()
    fmt.setSampleFormat(QAudioFormat.Float)
    fmt.setChannelCount(2)
    fmt.setSampleRate(sr)
    dec.setAudioFormat(fmt)
    chunks, errs = [], []
    loop = QEventLoop()

    def ready():
        b = dec.read()
        n = b.byteCount()
        if n > 0:
            chunks.append(np.frombuffer(bytes(b.constData())[:n], dtype=np.float32).copy())

    dec.bufferReady.connect(ready)
    dec.finished.connect(loop.quit)
    dec.error.connect(lambda *_: (errs.append(dec.errorString()), loop.quit()))
    dec.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
    dec.start()
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    dec.stop()
    if errs or not chunks:
        raise RuntimeError(errs[0] if errs else "nessun audio decodificato")
    return np.concatenate(chunks).reshape(-1, 2), sr


def load_mono(path: str):
    """Restituisce (audio mono float32 a 44.1 kHz, sample rate originale)."""
    data, sr = _read_any(path)
    mono = data.mean(axis=1) if data.shape[1] > 1 else data[:, 0]
    mono = resample(mono.astype(np.float32), sr, INTERNAL_SR)
    return np.ascontiguousarray(mono, dtype=np.float32), int(sr)


def save_audio(path: str, stereo: np.ndarray, sr_internal: int = INTERNAL_SR, sr_out: int | None = None):
    """Salva un array (n, 2) o (n,). Estensione: wav / flac / aiff."""
    sr_out = sr_out or sr_internal
    data = resample(stereo, sr_internal, sr_out)
    data = np.clip(data, -1.0, 1.0)
    ext = os.path.splitext(path)[1].lower()
    sf.write(path, data, sr_out, subtype=_SUBTYPES.get(ext))
