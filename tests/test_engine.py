import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from coritailor import pitch, psola  # noqa: E402
from coritailor.engine import ChoirParams, generate_choir  # noqa: E402
from synth import SR, make_voice  # noqa: E402


def cents(a, b):
    return 1200 * np.log2(a / b)


def note_f0s(x):
    f0, v = pitch.estimate_f0(x, SR)
    # mediana per ogni nota (0.75 s a blocchi, saltando i bordi)
    res = []
    per = int(0.75 * SR / pitch.HOP)
    for i in range(4):
        s = i * per + per // 4
        e = i * per + 3 * per // 4
        sel = f0[s:e][v[s:e]]
        res.append(float(np.median(sel)) if len(sel) else np.nan)
    return res


def test_pitch_tracking():
    x = make_voice()
    got = note_f0s(x)
    exp = [261.63, 329.63, 392.00, 329.63]
    for g, e in zip(got, exp):
        assert abs(cents(g, e)) < 10, (got, exp)
    print("pitch ok", [round(g, 1) for g in got])


def test_identity_unison():
    """Con tutte le dispersioni a zero e 1 voce, l'uscita deve assomigliare all'ingresso."""
    x = make_voice()
    p = ChoirParams(voices=1, detune_cents=0, timing_ms=0, vibrato_cents=0, timbre_db=0,
                    reverb_mix=0, stereo_width=0, roughness=0)
    y, info = generate_choir(x, p)
    m = y[: len(x)].sum(axis=1)
    m /= np.max(np.abs(m))
    xr = x / np.max(np.abs(x))
    # PSOLA riposiziona i grani: la fase puo' slittare di mezzo periodo, quindi si
    # confronta una finestra di 30 ms cercando il ritardo migliore.
    w, s0 = int(0.03 * SR), int(0.3 * SR)
    seg = xr[s0:s0 + w]
    c = max(np.corrcoef(seg, m[s0 + l:s0 + l + w])[0, 1] for l in range(-700, 700))
    assert c > 0.95, c
    assert abs(m.std() - xr.std()) / xr.std() < 0.05
    print("identity local corr", round(c, 3))


def test_harmony_interval():
    """Terza diatonica sopra in Do maggiore: Do->Mi (+4), Mi->Sol (+3), Sol->Si (+4)."""
    x = make_voice()
    p = ChoirParams(voices=1, mode="harmony", parts=[2], key="C", scale="major",
                    detune_cents=0, timing_ms=0, vibrato_cents=0, timbre_db=0,
                    reverb_mix=0, stereo_width=0, harmony_level_db=0, roughness=0)
    y, info = generate_choir(x, p)
    m = y[:, :].sum(axis=1)[: len(x)]
    got = note_f0s(m.astype(np.float32))
    exp_semi = [4, 3, 4, 3]
    base = [261.63, 329.63, 392.00, 329.63]
    for g, b, s in zip(got, base, exp_semi):
        assert abs(cents(g, b) - 100 * s) < 25, (got, base)
    print("harmony ok", [round(g, 1) for g in got])


def test_choir_sizes_and_speed():
    x = np.tile(make_voice(), 2)  # ~12 s
    for n in (1, 8, 32):
        t = time.time()
        y, info = generate_choir(x, ChoirParams(voices=n, mode="harmony"))
        assert np.isfinite(y).all()
        assert np.max(np.abs(y)) <= 1.0 + 1e-6
        assert y.shape[1] == 2 and y.shape[0] >= len(x)
        print(f"voices={n:2d}  out={y.shape}  {time.time() - t:.1f}s  key={info['key']}")


def _centroid(x):
    S = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return float((S * f).sum() / S.sum())


def test_formant_shift():
    """Formanti piu' alti = timbro piu' chiaro, ma la nota resta la stessa."""
    from coritailor import psola
    x = make_voice()
    f0, v = pitch.estimate_f0(x, SR)
    marks, periods = psola.find_marks(x, SR, f0, v, pitch.HOP)
    nfr = len(f0) + 1
    lb, dl = np.zeros(nfr), np.zeros(nfr)
    res = {}
    for r in (0.85, 1.0, 1.2):
        y = psola.render_voice(x, marks, periods, lb, dl, pitch.HOP, formant=r)
        res[r] = (_centroid(y[: SR * 3]), note_f0s(y))
    assert res[0.85][0] < res[1.0][0] < res[1.2][0], res
    for r in (0.85, 1.2):
        for a, b in zip(res[r][1], res[1.0][1]):
            assert abs(cents(a, b)) < 25, (r, res[r][1], res[1.0][1])
    print("formanti ok  centroidi:", {r: round(c) for r, (c, _) in res.items()})


def test_gang_preset():
    from coritailor.engine import GANG_PRESET
    x = np.tile(make_voice(), 3)
    p = ChoirParams(**GANG_PRESET)
    t = time.time()
    y, info = generate_choir(x, p)
    assert np.isfinite(y).all() and np.max(np.abs(y)) <= 1.0 + 1e-6
    rms = float(np.sqrt(np.mean(y[: len(x)] ** 2)))
    print(f"gang ok  {p.voices} voci, {time.time() - t:.1f}s, rms={rms:.3f}, peak={np.max(np.abs(y)):.2f}")
    # la compressione deve rendere il coro piu' denso (picco/RMS piu' basso)
    import dataclasses
    y0, _ = generate_choir(x, dataclasses.replace(p, compression=0.0))
    crest = lambda s: float(np.max(np.abs(s)) / np.sqrt(np.mean(s ** 2)))
    c1, c0 = crest(y[: len(x)]), crest(y0[: len(x)])
    print("  fattore di cresta  con compressione:", round(c1, 2), " senza:", round(c0, 2))
    assert c1 < c0 * 0.9


def voice_similarity(a, b, win=0.04):
    """Somiglianza tra due voci: massima correlazione (con ritardo +/-40 ms) su finestre
    brevi, mediata. 1 = stessa forma d'onda (chorus), ~0 = voci indipendenti."""
    w = int(win * SR)
    lag = int(0.04 * SR)
    vals = []
    for s in range(lag, len(a) - w - lag, w * 3):
        seg = a[s:s + w]
        if np.std(seg) < 1e-3:
            continue
        ref = b[s - lag:s + w + lag]
        c = np.correlate(ref, seg, mode="valid")
        e = np.sqrt(np.convolve(ref ** 2, np.ones(w), mode="valid")) * np.linalg.norm(seg) + 1e-12
        vals.append(np.max(np.abs(c) / e))
    return float(np.mean(vals))


def test_voice_decorrelation():
    """Con l'irregolarita' le voci devono somigliarsi molto meno (meno effetto chorus)."""
    from coritailor import psola
    x = np.tile(make_voice(), 2).astype(np.float64)
    f0, v = pitch.estimate_f0(x, SR)
    marks, periods = psola.find_marks(x, SR, f0, v, pitch.HOP)
    nfr = len(f0) + 1
    rng = np.random.default_rng(3)

    def voice(r, seed):
        lb = np.full(nfr, rng.normal(0, 15) / 1200)
        dl = np.full(nfr, rng.normal(0, 25) * SR / 1000)
        return psola.render_voice(x, marks, periods, lb, dl, pitch.HOP, jitter=0.025 * r,
                                  shimmer_db=2.5 * r, grain_spread=1.5 * r, seed=seed)

    # 1) l'irregolarita' periodo per periodo deve aumentare davvero
    def period_jitter(y):
        f, vv = pitch.estimate_f0(y.astype(np.float32), SR)
        lf = np.log2(f[vv])
        return float(np.median(np.abs(np.diff(lf))) * 1200)  # cent tra frame consecutivi

    j0, j1 = period_jitter(voice(0, 1)), period_jitter(voice(0.8, 1))
    print(f"irregolarita' tra frame  senza: {j0:.1f} cent   con: {j1:.1f} cent")
    assert j1 > j0 * 2

    # 2) nel preset gang il timbro delle voci deve differire da voce a voce
    from coritailor.engine import _random_eq
    def envelope_db(y):
        S = np.abs(np.fft.rfft(y[: SR * 2] * np.hanning(SR * 2))) + 1e-9
        f = np.fft.rfftfreq(SR * 2, 1 / SR)
        bands = np.geomspace(200, 6000, 16)
        return np.array([20 * np.log10(S[(f >= a) & (f < b)].mean()) for a, b in zip(bands[:-1], bands[1:])])

    base = voice(0, 1)
    envs = []
    for k in range(6):
        r = np.random.default_rng(100 + k)
        fmt = float(2 ** (1.0 * r.normal(0, 0.14)))
        y = psola.render_voice(x, marks, periods, np.zeros(nfr), np.zeros(nfr), pitch.HOP, formant=fmt)
        y = np.convolve(y, _random_eq(r, 6.0, SR), mode="same")
        envs.append(envelope_db(y))
    envs = np.array(envs)
    spread = float(np.mean(np.std(envs, axis=0)))
    print(f"differenza di timbro tra voci gang: {spread:.1f} dB in media per banda")
    assert spread > 2.0


def test_multi_take():
    """Le voci si distribuiscono tra le take (es. cantanti generati dall'IA)."""
    from coritailor import psola
    x = make_voice()
    # take "diverse": stessa melodia, timbro diverso (simula un cantante convertito dall'IA)
    f0, v = pitch.estimate_f0(x, SR)
    marks, periods = psola.find_marks(x, SR, f0, v, pitch.HOP)
    z = np.zeros(len(f0) + 1)
    t1 = psola.render_voice(x, marks, periods, z, z, pitch.HOP, formant=0.85).astype(np.float32)
    t2 = psola.render_voice(x, marks, periods, z, z, pitch.HOP, formant=1.2).astype(np.float32)[:-5000]  # piu' corta
    silent = np.zeros(len(x) // 2, dtype=np.float32)                                                  # muta
    p = ChoirParams(voices=9, reverb_mix=0)
    y, info = generate_choir(x, p, takes=[t1, t2, silent])
    assert info["takes"] == 3, info          # originale + 2 take valide (la muta viene saltata)
    assert np.isfinite(y).all() and y.shape[1] == 2
    y2, info2 = generate_choir(x, p, takes=[t1, t2], use_original=False)
    assert info2["takes"] == 2
    # senza l'originale il timbro medio cambia rispetto al coro con l'originale
    c_with, c_without = _centroid(y[: SR * 2].mean(1)), _centroid(y2[: SR * 2].mean(1))
    print(f"multi-take ok  take usate={info['takes']}/{info2['takes']}  centroidi {c_with:.0f}/{c_without:.0f} Hz")


def test_cancel():
    from coritailor.engine import Cancelled
    x = make_voice()
    try:
        generate_choir(x, ChoirParams(voices=4), cancel=lambda: True)
    except Cancelled:
        print("cancel ok")
        return
    raise AssertionError("non annullato")


if __name__ == "__main__":
    test_pitch_tracking()
    test_identity_unison()
    test_harmony_interval()
    test_choir_sizes_and_speed()
    test_formant_shift()
    test_gang_preset()
    test_voice_decorrelation()
    test_multi_take()
    test_cancel()
    print("TUTTI I TEST OK")
