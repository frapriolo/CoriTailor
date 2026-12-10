"""Tonalita', scale e armonizzazione diatonica."""
from __future__ import annotations

import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]
_KS_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_KS_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

# Parti armoniche in gradi di scala rispetto alla melodia (0 = melodia, 2 = terza sopra,
# 4 = quinta sopra, -7 = ottava sotto, 7 = ottava sopra...). Le voci le percorrono in ordine.
STYLES = {
    "triad": [0, 2, 4, -7, -5, 7],
    "thirds": [0, 2, -5, -7],
    "open": [0, -7, 4, 7],
}


def midi_from_hz(f):
    return 69.0 + 12.0 * np.log2(np.asarray(f) / 440.0)


def detect_key(f0, voiced):
    """Krumhansl-Schmuckler sulle zone intonate. Ritorna (tonica 0..11, 'major'|'minor')."""
    if voiced.sum() < 5:
        return 0, "major"
    pcs = np.round(midi_from_hz(f0[voiced])).astype(int) % 12
    hist = np.bincount(pcs, minlength=12).astype(float)
    best, best_c = (0, "major"), -2.0
    for mode, prof in (("major", _KS_MAJOR), ("minor", _KS_MINOR)):
        for tonic in range(12):
            c = np.corrcoef(hist, np.roll(prof, tonic))[0, 1]
            if np.isfinite(c) and c > best_c:
                best_c, best = c, (tonic, mode)
    return best


def degree_shift_semitones(midi, tonic, mode, offset_degrees):
    """Semitoni di cui spostare una nota per ottenere la nota della scala
    `offset_degrees` gradi sopra (o sotto) quella piu' vicina."""
    scale = np.array(MAJOR if mode == "major" else MINOR)
    cand = np.r_[scale, 12]
    k = np.asarray(midi, dtype=float) - tonic
    octv = np.floor(k / 12.0)
    r = k - 12.0 * octv
    idx = np.abs(r[..., None] - cand).argmin(-1)
    deg = 7 * octv + idx
    nearest_midi = tonic + 12.0 * octv + cand[idx]
    tdeg = deg + offset_degrees
    toct = np.floor(tdeg / 7.0)
    ti = (tdeg - 7.0 * toct).astype(int)
    target = tonic + 12.0 * toct + scale[ti]
    return target - nearest_midi
