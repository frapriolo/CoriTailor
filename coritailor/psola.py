"""TD-PSOLA: cambia l'intonazione (e il timing) di una voce mantenendo i formanti,
cioe' il timbro della persona. Ogni "voce" del coro e' una resa PSOLA con
contorni di intonazione e di ritardo propri."""
from __future__ import annotations

from bisect import bisect_left

import numpy as np
from scipy.signal import butter, filtfilt

T_MIN, T_MAX = 40, 700  # periodo in campioni (~63 Hz .. 1100 Hz a 44.1 kHz)


def find_marks(x: np.ndarray, sr: int, f0: np.ndarray, voiced: np.ndarray, hop: int, cancel=None):
    """Marcatori pitch-sincroni. Ritorna (marks, periods) come liste di int."""
    n = len(x)
    nfr = len(f0)
    x = np.nan_to_num(np.asarray(x), nan=0.0, posinf=0.0, neginf=0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        Tf = np.clip(np.nan_to_num(sr / np.asarray(f0, dtype=float), nan=T_MAX, posinf=T_MAX), T_MIN, T_MAX)
    b, a = butter(2, 1000.0 / (sr / 2.0))
    xl = filtfilt(b, a, x.astype(np.float64))

    marks, periods = [], []
    t = float(Tf[0])
    for _guard in range(4 * n // T_MIN + 16):  # tetto di sicurezza: mai piu' blocchi
        if t >= n:
            break
        if cancel is not None and _guard % 2000 == 0:
            cancel()
        k = min(int(t / hop + 0.5), nfr - 1)
        T = Tf[k]
        if voiced[k]:  # aggancio al picco locale del segnale filtrato
            lo = max(int(t - 0.3 * T), 0)
            hi = min(int(t + 0.3 * T) + 1, n)
            if hi > lo:
                t = lo + int(np.argmax(xl[lo:hi]))
        # il marcatore deve sempre avanzare: con salti d'ottava (frequenti nelle voci IA)
        # l'aggancio al picco poteva riportare indietro t e far girare il ciclo all'infinito
        if marks and int(t) <= marks[-1] + T_MIN // 2:
            t = marks[-1] + max(T_MIN // 2, 0.5 * T)
            if t >= n:
                break
        k = min(int(t / hop + 0.5), nfr - 1)
        T = Tf[k]
        marks.append(int(t))
        periods.append(int(round(T)))
        t = t + T
    return marks, periods


_WIN: dict[int, np.ndarray] = {}


def _window(L: int) -> np.ndarray:
    w = _WIN.get(L)
    if w is None:
        w = (0.5 * (1.0 - np.cos(2.0 * np.pi * np.arange(2 * L) / (2 * L)))).astype(np.float32)
        _WIN[L] = w
    return w


_AR: dict[int, np.ndarray] = {}


def _arange(L: int) -> np.ndarray:
    a = _AR.get(L)
    if a is None:
        a = np.arange(2 * L, dtype=np.float32)
        _AR[L] = a
    return a


def render_voice(x, marks, periods, log2_ratio, delay, hop, formant=1.0, cancel=None,
                 jitter=0.0, shimmer_db=0.0, grain_spread=0.0, seed=0):
    """Sintetizza una voce.

    x          segnale mono originale
    marks      marcatori di analisi (campioni)
    periods    periodo locale a ogni marcatore (campioni)
    log2_ratio contorno (per frame, len = nfr+1) del rapporto di intonazione, in ottave
    delay      contorno (per frame, len = nfr+1) del ritardo in campioni
               (positivo = la voce "anticipa" l'originale)
    formant    rapporto dei formanti (>1 = voce piu' "piccola/chiara", <1 = piu' "grande/scura"),
               indipendente dall'intonazione: ogni grano viene ricampionato prima della
               sovrapposizione.
    jitter       irregolarita' casuale di ogni periodo (frazione, es. 0.02 = 2%)
    shimmer_db   irregolarita' casuale dell'ampiezza di ogni periodo
    grain_spread scelta casuale del grano di partenza entro +/- N periodi
                 Questi tre parametri rendono la "forma d'onda fine" di ogni voce diversa
                 dalle altre: senza, voci copiate dalla stessa sorgente sommandosi
                 suonano come un chorus.
    """
    import math
    import random
    rnd = random.Random(seed)
    sh = shimmer_db / 8.685889638
    use_rand = jitter > 0 or sh > 0 or grain_spread > 0
    L_prev = periods[0]
    n = len(x)
    formant = float(np.clip(formant, 0.7, 1.5))
    pad = int(max(periods) * 1.6) + 8
    xp = np.pad(x.astype(np.float32), (pad, pad))
    out = np.zeros(n + 2 * pad, dtype=np.float32)
    lb = list(map(float, log2_ratio))
    dl = list(map(float, delay))
    nfr = len(lb) - 1
    nm = len(marks)
    inv = 1.0 / hop
    t = 0.0
    it = 0
    while t < n:
        p = t * inv
        i = int(p)
        if i >= nfr:
            i = nfr - 1
        f = p - i
        if f > 1.0:
            f = 1.0
        l0 = lb[i]
        lbv = l0 + (lb[i + 1] - l0) * f
        ta = t + dl[i]
        if grain_spread > 0:
            ta += rnd.uniform(-grain_spread, grain_spread) * L_prev
        if ta < 0.0:
            ta = 0.0
        elif ta > n - 1:
            ta = n - 1.0
        j = bisect_left(marks, ta)
        if j >= nm:
            j = nm - 1
        elif j > 0 and ta - marks[j - 1] < marks[j] - ta:
            j -= 1
        m = marks[j]
        L = periods[j]
        beta = 2.0 ** lbv
        c = int(t + 0.5) + pad
        g = 1.0 / beta
        if sh > 0:
            g *= math.exp(rnd.gauss(0.0, sh))
        if formant == 1.0:
            out[c - L : c + L] += xp[m + pad - L : m + pad + L] * _window(L) * g
        else:
            Lr = int(L * formant + 0.5)
            if Lr < 4:
                Lr = 4
            seg = xp[m + pad - Lr : m + pad + Lr] * _window(Lr)
            pos = _arange(L) * ((2 * Lr - 1) / (2 * L - 1))
            i0 = pos.astype(np.intp)
            fr_ = pos - i0
            i1 = np.minimum(i0 + 1, 2 * Lr - 1)
            out[c - L : c + L] += (seg[i0] * (1.0 - fr_) + seg[i1] * fr_) * g
        step = L / beta
        if jitter > 0:
            step *= min(1.5, max(0.5, 1.0 + rnd.gauss(0.0, jitter)))
        t += step
        L_prev = L
        it += 1
        if cancel is not None and (it & 2047) == 0:
            cancel()
    return out[pad : pad + n]
