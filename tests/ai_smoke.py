"""Prova completa del motore IA (installazione + 2 cantanti) su una macchina pulita.
Usato dalla compilazione GitHub su Windows: lo stesso percorso che fa l'app."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np  # noqa: E402

from coritailor import ai_voices as A  # noqa: E402
from coritailor.engine import AI_CHOIR_PRESET, ChoirParams, generate_choir  # noqa: E402
from synth import make_voice  # noqa: E402


def log(m):
    print(m, flush=True)


t0 = time.time()
A.install(log=log)
print(f"### installazione: {time.time() - t0:.0f} s", flush=True)
assert A.is_installed()

t1 = time.time()
singers = A.ensure_builtin_voices(2, log=log)
print(f"### voci integrate: {time.time() - t1:.0f} s", flush=True)

x = make_voice()
x = np.asarray(x, dtype=np.float32)
t2 = time.time()
takes = A.convert_many(x, [(ref, A.octave_for(g, 220.0)) for ref, g, _ in singers], "turbo", log=log)
print(f"### conversione 2 cantanti: {time.time() - t2:.0f} s  {A.LAST_STATS}", flush=True)
assert len(takes) == 2 and all(np.isfinite(t).all() and np.abs(t).max() > 0.01 for t in takes)

p = AI_CHOIR_PRESET if isinstance(AI_CHOIR_PRESET, ChoirParams) else ChoirParams(**AI_CHOIR_PRESET)
out, info = generate_choir(x, p, takes=takes)
assert np.isfinite(out).all()
print("### CORO IA OK", info["voices"], "voci,", info["takes"], "take", flush=True)
