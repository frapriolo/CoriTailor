"""Libreria delle voci dei cantanti (persone che hanno dato il consenso).

Ogni voce e' un file WAV mono 44.1 kHz + una scheda JSON con nome, genere e data del
consenso. Le voci servono come "timbro di riferimento" per i cantanti IA del coro.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
import uuid

import numpy as np
import soundfile as sf

from .audio_io import INTERNAL_SR, load_mono

# Frasi da leggere: varie, con tutte le vocali e molte consonanti dell'italiano, e un
# pezzetto "cantato/gridato" per catturare anche la voce con energia.
PHRASES = [
    "Ogni sera, quando le luci si accendono sul palco, sentiamo il cuore battere forte. "
    "Cantiamo insieme, a voce piena, finché la piazza intera non risponde: oh-oh-oh, ancora una volta!",
    "Il vento d'estate porta lontano le nostre canzoni: chitarre, tamburi e mille voci felici. "
    "Gridiamo il ritornello senza paura, tutti insieme: eh-eh-eh, più forte che mai!",
    "Giulia guarda il cielo azzurro e sorride: domani partiremo presto, zaino in spalla e musica nelle orecchie. "
    "Su le mani, cantate con noi: na-na-na, non fermatevi adesso!",
]

TARGET_SECONDS = (10, 25)  # durata consigliata della registrazione


def library_dir() -> str:
    override = os.environ.get("CORITAILOR_VOICES_DIR")
    if override:
        return override
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/CoriTailor/voci-libreria")
    return os.path.expanduser("~/.local/share/coritailor/voci-libreria")


def _slug(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", name.strip()).strip("-").lower()
    return s or "voce"


def prepare(audio: np.ndarray, sr: int = INTERNAL_SR) -> np.ndarray:
    """Pulisce una registrazione: toglie il silenzio iniziale/finale, normalizza."""
    x = np.asarray(audio, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    x = x - float(np.mean(x))
    if len(x) == 0:
        return x
    win = max(1, int(0.02 * sr))
    n = len(x) // win
    if n > 0:
        env = np.sqrt(np.mean(x[: n * win].reshape(n, win) ** 2, axis=1))
        thr = max(1e-4, 0.05 * float(np.percentile(env, 95)))
        on = np.flatnonzero(env > thr)
        if len(on):
            a = max(0, (on[0] - 5) * win)
            b = min(len(x), (on[-1] + 6) * win)
            x = x[a:b]
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > 0:
        x = x / peak * 0.89
    return x.astype(np.float32)


def check(audio: np.ndarray, sr: int = INTERNAL_SR):
    """Ritorna (ok, messaggio) sulla qualita' della registrazione."""
    dur = len(audio) / sr
    if dur < 5:
        return False, f"Registrazione troppo corta ({dur:.0f} s): leggi tutta la frase (almeno 10 s)."
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if peak < 0.02:
        return False, "Non sento quasi niente: avvicinati al microfono e riprova."
    if dur < TARGET_SECONDS[0]:
        return True, f"Va bene, ma un po' corta ({dur:.0f} s): con 10–25 s il risultato è migliore."
    return True, f"Ottima: {dur:.0f} s."


def list_voices():
    """[{id, name, gender, path, consent, created, seconds}] ordinate per data."""
    d = library_dir()
    out = []
    if not os.path.isdir(d):
        return out
    for f in os.listdir(d):
        if not f.endswith(".json"):
            continue
        try:
            meta = json.load(open(os.path.join(d, f)))
        except Exception:  # noqa: BLE001
            continue
        wav = os.path.join(d, meta.get("file", ""))
        if os.path.exists(wav):
            meta["path"] = wav
            out.append(meta)
    return sorted(out, key=lambda m: m.get("created", ""))


def add_voice(name: str, gender: str, audio: np.ndarray, sr: int = INTERNAL_SR,
              consent: bool = False, source: str = "registrazione") -> dict:
    if not consent:
        raise ValueError("Serve la conferma del consenso della persona.")
    name = name.strip()
    if not name:
        raise ValueError("Scrivi il nome della persona.")
    if gender not in ("m", "f"):
        raise ValueError("Scegli uomo o donna.")
    x = prepare(audio, sr)
    ok, msg = check(x, sr)
    if not ok:
        raise ValueError(msg)
    d = library_dir()
    os.makedirs(d, exist_ok=True)
    vid = f"{_slug(name)}-{uuid.uuid4().hex[:6]}"
    sf.write(os.path.join(d, vid + ".wav"), x, sr, subtype="PCM_24")
    meta = dict(id=vid, name=name, gender=gender, file=vid + ".wav", consent=True, source=source,
                created=_dt.datetime.now().isoformat(timespec="seconds"), seconds=round(len(x) / sr, 1))
    with open(os.path.join(d, vid + ".json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    meta["path"] = os.path.join(d, vid + ".wav")
    return meta


def add_voice_from_file(name: str, gender: str, path: str, consent: bool) -> dict:
    x, _ = load_mono(path)
    return add_voice(name, gender, x, INTERNAL_SR, consent, source=os.path.basename(path))


def remove_voice(vid: str):
    d = library_dir()
    for ext in (".wav", ".json"):
        p = os.path.join(d, vid + ext)
        if os.path.exists(p):
            os.remove(p)


def update_voice(vid: str, name: str, gender: str) -> dict:
    """Cambia nome e genere di una voce gia' salvata."""
    name = name.strip()
    if not name:
        raise ValueError("Il nome non può essere vuoto.")
    if gender not in ("m", "f"):
        raise ValueError("Scegli uomo o donna.")
    p = os.path.join(library_dir(), vid + ".json")
    meta = json.load(open(p))
    meta.update(name=name, gender=gender)
    with open(p, "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    meta["path"] = os.path.join(library_dir(), meta["file"])
    return meta
