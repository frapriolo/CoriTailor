"""Genera una "voce" sintetica per i test: note con armoniche e formanti, una consonante rumorosa."""
import numpy as np
from scipy.signal import lfilter

SR = 44100


def make_voice(notes_hz=(261.63, 329.63, 392.00, 329.63), note_len=0.7, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for f in notes_hz:
        n = int(SR * note_len)
        t = np.arange(n) / SR
        ph = 2 * np.pi * np.cumsum(np.full(n, f)) / SR
        sig = sum(np.sin(h * ph) / h for h in range(1, 25) if h * f < 8000)
        # due formanti grossolani (risonatori)
        for fc, bw in ((700, 120), (1200, 150)):
            r = np.exp(-np.pi * bw / SR)
            th = 2 * np.pi * fc / SR
            sig = sig + 0.8 * lfilter([1 - r], [1, -2 * r * np.cos(th), r * r], sig)
        env = np.minimum(1, np.minimum(t / 0.03, (note_len - t) / 0.05))
        out.append(sig * env)
        out.append(rng.standard_normal(int(SR * 0.05)) * 0.02)  # piccolo soffio tra le note
    x = np.concatenate(out)
    x = x / np.max(np.abs(x)) * 0.7
    return x.astype(np.float32)
