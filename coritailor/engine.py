"""Motore del coro: da una voce mono a un coro stereo di N voci."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
from scipy.signal import butter, firwin2, lfilter, oaconvolve, sosfilt

from . import harmony, pitch, psola
from .audio_io import INTERNAL_SR

HOP = pitch.HOP


class Cancelled(Exception):
    pass


@dataclass
class ChoirParams:
    voices: int = 12                 # dimensione del coro
    mode: str = "unison"             # "unison" | "harmony"
    harmony_style: str = "triad"     # chiave di harmony.STYLES
    parts: Optional[list] = None     # parti personalizzate (gradi di scala), sovrascrive lo stile
    key: str = "auto"                # "auto" oppure nome nota ("C", "F#", ...)
    scale: str = "auto"              # "auto" | "major" | "minor"
    harmony_level_db: float = -3.0   # livello delle parti armoniche rispetto alla melodia
    octave_mix: float = 0.0          # frazione di voci raddoppiate all'ottava (0..1)
    detune_cents: float = 18.0       # dispersione dell'intonazione tra le voci
    timing_ms: float = 25.0          # dispersione del timing tra le voci
    vibrato_cents: float = 8.0       # profondita' massima del vibrato aggiunto
    timbre_db: float = 3.0           # variazione di timbro (EQ casuale per voce)
    stereo_width: float = 0.8        # 0..1
    reverb_mix: float = 0.0          # 0..1 (spento di default: lo decidi tu)
    reverb_time: float = 1.8         # secondi
    dry_mix: float = 0.0             # quota della voce originale
    normalize_db: float = -1.0
    seed: int = 1
    # --- gang vocal: ogni voce diventa "una persona diversa", non una copia scordata
    formant_var: float = 0.0         # 0..1 varieta' dei formanti (voci piu' grandi/piccole)
    grit: float = 0.0                # 0..1 grinta: saturazione + raucedine da voce gridata
    compression: float = 0.0         # 0..1 compressione "a muro" del coro
    echo: float = 0.0                # 0..1 eco/rimbalzo da stadio
    syllable_ms: float = 0.0         # scarto di timing veloce, sillaba per sillaba
    wobble_cents: float = 0.0        # instabilita' veloce dell'intonazione
    roughness: float = 0.3           # 0..1 irregolarita' periodo per periodo: separa le voci


GANG_PRESET = dict(  # meno grinta e compressione: prima suonava distorto
    voices=32, mode="unison", octave_mix=0.30, detune_cents=20.0, timing_ms=30.0,
    vibrato_cents=4.0, timbre_db=4.0, stereo_width=1.0, reverb_mix=0.0, reverb_time=1.8,
    dry_mix=0.0, formant_var=0.6, grit=0.15, compression=0.35, echo=0.0,
    syllable_ms=12.0, wobble_cents=12.0, roughness=0.5,
)

# Con i cantanti IA le voci sono gia' persone diverse: il DSP deve solo raddoppiarle con
# naturalezza, senza "sporcarle". La tua voce originale resta davanti (dry_mix).
AI_CHOIR_PRESET = dict(
    voices=18, mode="unison", octave_mix=0.0, detune_cents=8.0, timing_ms=18.0,
    vibrato_cents=3.0, timbre_db=2.0, stereo_width=1.0, reverb_mix=0.0, reverb_time=1.8,
    dry_mix=0.7, formant_var=0.2, grit=0.0, compression=0.3, echo=0.0,
    syllable_ms=6.0, wobble_cents=6.0, roughness=0.3,
)


def _smooth_noise(nfr, rate_hz, fr, rng):
    npts = int(nfr / fr * rate_hz) + 3
    pts = rng.standard_normal(npts)
    t = np.arange(nfr) / fr * rate_hz
    return np.interp(t, np.arange(npts), pts)


def _random_eq(rng, db, sr, ntaps=255):
    if db <= 0.01:
        return None
    freqs = np.geomspace(150.0, 8000.0, 11)  # piu' bande = "colore" della voce piu' personale
    gains = rng.uniform(-db, db, len(freqs))
    # brillantezza personale: voci piu' scure o piu' "taglienti" (dB per ottava attorno a 1 kHz)
    tilt = rng.normal(0.0, db / 3.0)
    gains = gains + tilt * np.log2(freqs / 1000.0)
    grid = np.linspace(0.0, sr / 2.0, 128)
    g = np.interp(np.log(np.maximum(grid, 20.0)), np.log(freqs), gains)
    g = np.clip(g, -18.0, 12.0)
    return firwin2(ntaps, grid / (sr / 2.0), 10.0 ** (g / 20.0))


def _reverb_ir(rng, sr, seconds, predelay_ms=18.0):
    n = int(sr * seconds * 1.2) + 1
    t = np.arange(n) / sr
    env = np.exp(-6.9 * t / max(seconds, 0.1))
    irs = []
    for _ in range(2):
        noise = rng.standard_normal(n) * env
        noise = lfilter([0.55], [1.0, -0.45], noise)           # smorza gli acuti
        tail = lfilter([0.3], [1.0, -0.7], noise)               # coda piu' scura
        mixw = np.clip(t / seconds, 0, 1)
        irs.append((1 - mixw) * noise + mixw * tail)
    ir = np.stack(irs, axis=1)
    pre = int(sr * predelay_ms / 1000.0)
    ir = np.vstack([np.zeros((pre, 2)), ir])
    return ir / np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))


def _echo_ir(rng, sr):
    """Rimbalzi discreti (gradinate/tribune) con coda sfumata, stereo."""
    taps = [(0.115, 1.0), (0.23, 0.55), (0.37, 0.32), (0.55, 0.18)]
    n = int(sr * 0.9)
    ir = np.zeros((n, 2))
    sm = int(sr * 0.03)
    for ch, spread in ((0, 1.0), (1, 1.09)):
        for dly, lvl in taps:
            s = rng.standard_normal(sm) * np.exp(-np.arange(sm) / (0.35 * sm))
            s = lfilter([0.35], [1.0, -0.65], s)  # piu' scuro a ogni rimbalzo
            s *= lvl / np.sqrt(np.sum(s ** 2) + 1e-12)
            a = int(dly * spread * sr)
            ir[a:a + sm, ch] += s[: max(0, min(sm, n - a))]
    return ir


def _compress(bus, sr, amount):
    """Compressore a rilevamento RMS levigato (~40 ms): rende il coro un 'muro'."""
    power = (bus[:, 0].astype(np.float64) ** 2 + bus[:, 1].astype(np.float64) ** 2) / 2.0
    a = 1.0 - np.exp(-1.0 / (0.04 * sr))
    rms = np.sqrt(lfilter([a], [1.0, -(1.0 - a)], power)) + 1e-6
    th = np.percentile(rms[:: max(1, len(rms) // 50000)], 35)
    ratio = 2.0 + 8.0 * amount
    over = np.maximum(rms / th, 1.0)
    gain = over ** (1.0 / ratio - 1.0)
    out = bus * gain[:, None]
    # limitatore morbido: appiattisce i picchi veloci che il rilevatore RMS non vede
    ref = 1.8 * float(np.sqrt(np.mean(out.astype(np.float64) ** 2))) + 1e-9
    mix = min(1.0, 1.5 * amount)
    out = (1.0 - mix) * out + mix * ref * np.tanh(out / ref)
    return out.astype(np.float32)


TAKE_TIMEOUT_S = 30.0


class _TakeTimeout(Exception):
    pass


def generate_choir(x, p: ChoirParams, progress: Callable | None = None, cancel: Callable | None = None,
                   takes=None, use_original: bool = True):
    """x: mono float a INTERNAL_SR. Ritorna (stereo float32 (n, 2), info).

    takes: altre take (mono, 44.1 kHz) della stessa parte, per esempio la tua voce
           trasformata dall'IA in cantanti diversi. Le voci del coro vengono distribuite
           tra le take: e' questo che rende il coro fatto di "persone" diverse.
    use_original: se False, la take originale non canta nel coro (serve solo da guida).
    """
    sr = INTERNAL_SR
    t0 = time.time()
    x = np.asarray(x, dtype=np.float32)
    n = len(x)
    if n < sr // 4:
        raise ValueError("Il file audio e' troppo corto (minimo ~0.25 s).")

    def _cancel():
        if cancel is not None and cancel():
            raise Cancelled()

    def _prog(f, msg):
        if progress is not None:
            progress(float(f), msg)

    rng = np.random.default_rng(p.seed)
    N = int(max(1, p.voices))
    fr = sr / HOP

    # 1) intonazione
    _prog(0.0, "Analisi dell'intonazione...")
    f0, voiced = pitch.estimate_f0(x, sr, cancel=_cancel)
    nfr = len(f0)
    if voiced.sum() < 5:
        raise ValueError("Non trovo una melodia intonata nel file: serve una voce cantata o parlata chiara.")
    _prog(0.12, "Individuazione dei periodi...")
    marks, periods = psola.find_marks(x, sr, f0, voiced, HOP)

    # forza di "voce intonata" (0..1) levigata: spegne ogni spostamento di pitch dove non c'e' pitch
    k = np.ones(5) / 5.0
    vstr = np.convolve(voiced.astype(float), k, mode="same")

    # take disponibili (la principale + quelle aggiuntive, allineate alla stessa lunghezza)
    srcs = []
    if use_original or not takes:
        srcs.append(dict(x=x, f0=f0, voiced=voiced, marks=marks, periods=periods, vstr=vstr))
    skipped = 0
    for ti, t in enumerate(takes or []):
        _cancel()
        _prog(0.12, f"Analisi della take {ti + 1} di {len(takes)}...")
        t = np.nan_to_num(np.asarray(t, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
        t = np.pad(t, (0, max(0, n - len(t))))[:n]
        t_start = time.time()

        def _take_cancel():  # annullabile e con un tempo massimo: una take difficile si salta
            _cancel()
            if time.time() - t_start > TAKE_TIMEOUT_S:
                raise _TakeTimeout()
        try:
            tf0, tv = pitch.estimate_f0(t, sr, cancel=_take_cancel)
            if tv.sum() < 5:
                skipped += 1
                continue  # take senza voce intonata: si salta
            tm, tp = psola.find_marks(t, sr, tf0, tv, HOP, cancel=_take_cancel)
        except _TakeTimeout:
            skipped += 1
            _prog(0.12, f"Take {ti + 1} saltata (analisi troppo lunga)")
            continue
        srcs.append(dict(x=t, f0=tf0, voiced=tv, marks=tm, periods=tp,
                         vstr=np.convolve(tv.astype(float), k, mode="same")))
    if not srcs:
        srcs.append(dict(x=x, f0=f0, voiced=voiced, marks=marks, periods=periods, vstr=vstr))
    for s_ in srcs:
        s_["midi"] = harmony.midi_from_hz(s_["f0"])
    S = len(srcs)

    # 2) tonalita' e parti
    midi = harmony.midi_from_hz(f0)
    key_info = None
    if p.mode == "harmony":
        if p.key == "auto" or p.scale == "auto":
            a_tonic, a_mode = harmony.detect_key(f0, voiced)
        tonic = a_tonic if p.key == "auto" else harmony.NOTE_NAMES.index(p.key)
        mode = a_mode if p.scale == "auto" else p.scale
        key_info = (tonic, mode)
        parts = p.parts or harmony.STYLES.get(p.harmony_style, harmony.STYLES["triad"])
        offsets = [parts[i % len(parts)] for i in range(N)]
    else:
        offsets = [0] * N

    n_oct = int(round(np.clip(p.octave_mix, 0, 1) * N))
    oct_shift = [0.0] * N
    for j, vi in enumerate(rng.permutation(N)[:n_oct]):
        oct_shift[vi] = 12.0 if j % 2 == 0 else -12.0

    # 3) pan
    if N == 1:
        pans = np.array([0.0])
    else:
        pans = np.linspace(-1, 1, N) * p.stereo_width
        pans = np.clip(pans[rng.permutation(N)] + rng.normal(0, 0.04, N), -1, 1)

    shift_cache = {}
    bus = np.zeros((n, 2), dtype=np.float32)
    tt = np.arange(nfr + 1) / fr

    grit_noise = None
    if p.grit > 0:  # rumore "raucedine" filtrato 1.5-6 kHz, lo stesso per tutte, con offset diversi
        M = sr * 5
        g = rng.standard_normal(M)
        sos = butter(2, [1500.0, 6000.0], btype="bandpass", fs=sr, output="sos")
        g = sosfilt(sos, g)
        g = (g / (np.std(g) + 1e-12)).astype(np.float32)
        grit_noise = np.tile(g, n // M + 2)
    env_a = 1.0 - np.exp(-1.0 / (0.012 * sr))

    for vi in range(N):
        _cancel()
        _prog(0.15 + 0.7 * vi / N, f"Voce {vi + 1} di {N}...")

        si = vi % S
        src = srcs[si]
        off = offsets[vi]
        if off != 0 and key_info is not None:
            if (si, off) not in shift_cache:
                semis = harmony.degree_shift_semitones(src["midi"], key_info[0], key_info[1], off)
                semis = np.convolve(semis, np.ones(7) / 7.0, mode="same")
                shift_cache[(si, off)] = semis
            semis = shift_cache[(si, off)]
        else:
            semis = np.zeros(nfr)
        semis = semis + oct_shift[vi]

        det = np.clip(rng.normal(0, p.detune_cents), -2.2 * p.detune_cents, 2.2 * p.detune_cents)
        cents = det + _smooth_noise(nfr, 0.7, fr, rng) * p.detune_cents * 0.35
        vdepth = rng.uniform(0.3, 1.0) * p.vibrato_cents
        vrate = rng.uniform(4.5, 6.2)
        cents = cents + vdepth * np.sin(2 * np.pi * vrate * tt[:nfr] + rng.uniform(0, 2 * np.pi))
        if p.wobble_cents > 0:  # instabilita' veloce: ognuno "tira" la nota a modo suo
            cents = cents + _smooth_noise(nfr, rng.uniform(2.0, 5.0), fr, rng) * p.wobble_cents

        lb = (semis / 12.0 + cents / 1200.0) * src["vstr"]
        lb = np.append(lb, lb[-1])

        d_static = np.clip(rng.normal(0, p.timing_ms), -2.2 * p.timing_ms, 2.2 * p.timing_ms)
        d_ms = d_static + _smooth_noise(nfr, 0.5, fr, rng) * p.timing_ms * 0.3
        if p.syllable_ms > 0:  # ogni cantante e' un po' avanti/indietro su ogni sillaba
            d_ms = d_ms + _smooth_noise(nfr, rng.uniform(1.5, 3.5), fr, rng) * p.syllable_ms
        delay = np.append(d_ms, d_ms[-1]) * sr / 1000.0

        # formanti: voci piu' grandi/gravi o piu' piccole/chiare, a prescindere dalla nota
        formant = 1.0
        if p.formant_var > 0:
            bias = 0.2 * float(np.clip(np.mean(semis[src["voiced"]]) / 12.0, -1.0, 1.0))
            formant = float(2.0 ** (p.formant_var * (bias + rng.normal(0.0, 0.14))))

        r = float(np.clip(p.roughness, 0.0, 1.0))
        v = psola.render_voice(src["x"], src["marks"], src["periods"], lb, delay, HOP, formant=formant,
                               cancel=_cancel, jitter=0.025 * r, shimmer_db=2.5 * r,
                               grain_spread=1.5 * r,
                               seed=int(rng.integers(0, 2 ** 31))).astype(np.float64)

        h = _random_eq(rng, p.timbre_db, sr)
        if h is not None:
            v = oaconvolve(v, h, mode="same")

        if p.grit > 0:  # voce gridata: saturazione + raucedine che segue l'inviluppo
            ref = float(np.percentile(np.abs(v[::37]), 99)) + 1e-9
            drive = 1.0 + 5.0 * p.grit
            u = np.tanh(drive * v / ref) / np.tanh(drive)
            env = lfilter([env_a], [1.0, -(1.0 - env_a)], np.abs(u))
            s0 = int(rng.integers(0, sr * 5))
            u = u + 0.35 * p.grit * env * grit_noise[s0:s0 + n]
            v = u * ref

        gain = 10.0 ** (rng.uniform(-1.5, 1.5) / 20.0)
        if off != 0:
            gain *= 10.0 ** (p.harmony_level_db / 20.0)
        theta = (pans[vi] + 1.0) * np.pi / 4.0
        bus[:, 0] += (v * gain * np.cos(theta)).astype(np.float32)
        bus[:, 1] += (v * gain * np.sin(theta)).astype(np.float32)

    bus /= np.sqrt(N)
    if p.dry_mix > 0:
        bus += (p.dry_mix * x / np.sqrt(2.0))[:, None].astype(np.float32)

    # 4) trattamento del "muro di voci"
    _prog(0.86, "Compressione e presenza...")
    if p.grit > 0 or p.compression > 0:
        hp = butter(2, 90.0, btype="highpass", fs=sr, output="sos")
        bus = sosfilt(hp, bus, axis=0).astype(np.float32)
    if p.grit > 0:
        pres = butter(2, 1800.0, btype="highpass", fs=sr, output="sos")
        bus = bus + (0.25 * p.grit * sosfilt(pres, bus, axis=0)).astype(np.float32)
    if p.compression > 0:
        _cancel()
        bus = _compress(bus, sr, p.compression)

    # 5) riverbero ed eco da stadio
    _prog(0.9, "Riverbero ed eco...")
    tail_s = 0.1
    if p.reverb_mix > 0:
        tail_s = max(tail_s, p.reverb_time * 1.2 + 0.2)
    if p.echo > 0:
        tail_s = max(tail_s, 1.0)
    tail = int(sr * tail_s)
    out = np.zeros((n + tail, 2), dtype=np.float32)
    out[:n] = bus
    padded = np.zeros((n + tail, 2))
    padded[:n] = bus
    if p.reverb_mix > 0:
        _cancel()
        ir = _reverb_ir(rng, sr, p.reverb_time)
        for c in range(2):
            wet = oaconvolve(padded[:, c], ir[:, c])[: n + tail]
            out[:, c] += (p.reverb_mix * wet).astype(np.float32)
    if p.echo > 0:
        _cancel()
        eir = _echo_ir(rng, sr)
        for c in range(2):
            wet = oaconvolve(padded[:, c], eir[:, c])[: n + tail]
            out[:, c] += (0.6 * p.echo * wet).astype(np.float32)

    # 5) normalizzazione
    peak = float(np.max(np.abs(out)))
    if peak > 0:
        out *= (10.0 ** (p.normalize_db / 20.0)) / peak
    _prog(1.0, "Fatto")

    info = {
        "voices": N,
        "takes": S,
        "skipped_takes": skipped,
        "duration": n / sr,
        "elapsed": time.time() - t0,
        "key": None if key_info is None else f"{harmony.NOTE_NAMES[key_info[0]]} {'maggiore' if key_info[1] == 'major' else 'minore'}",
    }
    return out, info
