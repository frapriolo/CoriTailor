"""Uso da terminale:  python main.py --cli voce.wav coro.wav --voices 16 --mode harmony"""
from __future__ import annotations

import argparse
import sys

from .audio_io import INTERNAL_SR, load_mono, save_audio
from .engine import GANG_PRESET, ChoirParams, generate_choir


def main(argv=None):
    ap = argparse.ArgumentParser(prog="CoriTailor", description="Trasforma una voce singola in un coro.")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--voices", type=int, default=12, help="dimensione del coro (1-64)")
    ap.add_argument("--mode", choices=["unison", "harmony"], default="unison")
    ap.add_argument("--style", choices=["triad", "thirds", "open"], default="triad")
    ap.add_argument("--key", default="auto", help="auto oppure C, C#, D, ...")
    ap.add_argument("--scale", choices=["auto", "major", "minor"], default="auto")
    ap.add_argument("--detune", type=float, default=18.0, help="cent")
    ap.add_argument("--timing", type=float, default=25.0, help="ms")
    ap.add_argument("--reverb", type=float, default=0.25, help="0..1")
    ap.add_argument("--reverb-time", type=float, default=1.8, help="secondi")
    ap.add_argument("--dry", type=float, default=0.0, help="quota voce originale 0..1")
    ap.add_argument("--octaves", type=float, default=0.0, help="quota voci raddoppiate all'ottava 0..1")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--gang", action="store_true", help="preset gang vocal / stadio")
    a = ap.parse_args(argv)

    x, sr = load_mono(a.input)
    if a.gang:
        cfg = dict(GANG_PRESET)
        if a.voices != 12:  # --voices esplicito vince sul preset
            cfg["voices"] = a.voices
        cfg.update(mode=a.mode, harmony_style=a.style, key=a.key, scale=a.scale, seed=a.seed)
        p = ChoirParams(**cfg)
    else:
        p = ChoirParams(voices=max(1, min(64, a.voices)), mode=a.mode, harmony_style=a.style, key=a.key,
                        scale=a.scale, detune_cents=a.detune, timing_ms=a.timing, reverb_mix=a.reverb,
                        reverb_time=a.reverb_time, dry_mix=a.dry, octave_mix=a.octaves, seed=a.seed)
    out, info = generate_choir(x, p, progress=lambda f, m: print(f"\r{int(f * 100):3d}%  {m:<40}", end="", file=sys.stderr))
    print(file=sys.stderr)
    save_audio(a.output, out, INTERNAL_SR, sr)
    print(f"OK: {a.output}  ({info['voices']} voci, {info['elapsed']:.1f} s" + (f", {info['key']}" if info['key'] else "") + ")")
