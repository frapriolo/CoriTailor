"""Stima dell'intonazione (F0) con l'algoritmo YIN, vettorializzato con numpy."""
from __future__ import annotations

import numpy as np
from scipy.signal import medfilt

HOP = 256  # campioni tra un frame di analisi e il successivo (~5.8 ms a 44.1 kHz)


def _runs(b: np.ndarray):
    idx = np.flatnonzero(np.diff(b.astype(np.int8))) + 1
    return np.r_[0, idx], np.r_[idx, len(b)]


def _clean_runs(v: np.ndarray, min_run: int, max_gap: int) -> np.ndarray:
    v = v.copy()
    if len(v) == 0:
        return v
    s, e = _runs(v)
    for a, b in zip(s, e):  # chiude i buchi brevi tra due zone intonate
        if not v[a] and (b - a) <= max_gap and a > 0 and b < len(v):
            v[a:b] = True
    s, e = _runs(v)
    for a, b in zip(s, e):  # elimina le zone intonate troppo brevi
        if v[a] and (b - a) < min_run:
            v[a:b] = False
    return v


def _fill(a: np.ndarray, default: float) -> np.ndarray:
    n = len(a)
    valid = ~np.isnan(a)
    if not valid.any():
        return np.full(n, default)
    idx = np.where(valid, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    out = a[idx]
    first = int(np.argmax(valid))
    out[:first] = out[first]
    return out


def estimate_f0(x, sr, fmin=65.0, fmax=1100.0, hop=HOP, thresh=0.15, cancel=None):
    """Ritorna (f0, voiced): f0 in Hz per frame (mantenuta nelle zone non intonate)
    e maschera booleana delle zone intonate."""
    x = np.asarray(x, dtype=np.float64)
    W = 1024
    tau_max = int(np.ceil(sr / fmin)) + 2
    tau_min = max(2, int(sr / fmax))
    frame = W + tau_max
    nfft = 1 << int(np.ceil(np.log2(frame)))
    n = len(x)
    nfr = n // hop + 1
    pad = frame // 2

    xp = np.pad(x, (pad, pad + frame + hop))
    cs = np.concatenate([[0.0], np.cumsum(xp * xp)])
    win = np.lib.stride_tricks.sliding_window_view(xp, frame)
    taus = np.arange(tau_max + 1)

    f0 = np.zeros(nfr)
    cmin = np.ones(nfr)
    rms = np.zeros(nfr)
    chunk = 400

    for c0 in range(0, nfr, chunk):
        if cancel is not None:
            cancel()
        c1 = min(nfr, c0 + chunk)
        starts = np.arange(c0, c1) * hop
        seg = win[starts]
        A = np.fft.rfft(seg[:, :W], nfft, axis=1)
        B = np.fft.rfft(seg, nfft, axis=1)
        r = np.fft.irfft(np.conj(A) * B, nfft, axis=1)[:, : tau_max + 1]
        e0 = cs[starts + W] - cs[starts]
        idx = starts[:, None] + taus[None, :]
        e2 = cs[idx + W] - cs[idx]
        d = np.maximum(e0[:, None] + e2 - 2.0 * r, 0.0)
        d[:, 0] = 0.0
        csum = np.cumsum(d[:, 1:], axis=1)
        cm = np.ones_like(d)
        cm[:, 1:] = d[:, 1:] * taus[1:] / (csum + 1e-12)
        cm[:, :tau_min] = 1.0

        m = c1 - c0
        rows = np.arange(m)
        below = cm < thresh
        has = below.any(axis=1)
        best = np.where(has, below.argmax(axis=1), cm.argmin(axis=1))
        for _ in range(60):  # scende fino al minimo locale
            nb = np.minimum(best + 1, tau_max)
            go = (cm[rows, nb] < cm[rows, best]) & has
            if not go.any():
                break
            best = best + go.astype(int)

        b0 = np.clip(best, 1, tau_max - 1)
        ya, yb, yc = cm[rows, b0 - 1], cm[rows, b0], cm[rows, b0 + 1]
        den = ya - 2.0 * yb + yc
        shift = np.where(np.abs(den) > 1e-12, 0.5 * (ya - yc) / np.where(den == 0, 1, den), 0.0)
        tau_i = b0 + np.clip(shift, -1.0, 1.0)
        f0[c0:c1] = sr / tau_i
        cmin[c0:c1] = cm[rows, best]
        rms[c0:c1] = np.sqrt(e0 / W)

    p95 = np.percentile(rms, 95) if nfr else 0.0
    loud = rms > max(1e-4, 0.015 * p95)
    voiced = (cmin < 0.3) & loud & (f0 > fmin) & (f0 < fmax)
    voiced = _clean_runs(voiced, min_run=4, max_gap=3)

    logf = np.log2(np.where(voiced, f0, np.nan))
    filled = _fill(logf, np.log2(200.0))

    # correzione degli errori d'ottava
    med = medfilt(filled, 9)
    diff = filled - med
    filled = np.where(np.abs(diff - 1.0) < 0.15, filled - 1.0, filled)
    filled = np.where(np.abs(diff + 1.0) < 0.15, filled + 1.0, filled)
    filled = medfilt(filled, 5)

    return 2.0 ** filled, voiced
