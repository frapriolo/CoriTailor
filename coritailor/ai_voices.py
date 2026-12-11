"""Cantanti IA: trasforma la tua take in voci di persone diverse con Seed-VC
(conversione vocale zero-shot per il canto, 44.1 kHz, che mantiene la melodia).

Il motore IA vive in un ambiente separato (Python 3.10 + PyTorch), installato una volta
sola in ~/Library/Application Support/CoriTailor/ai. I modelli (~1.5-2 GB) vengono
scaricati da Hugging Face alla prima conversione.

Seed-VC: https://github.com/Plachtaa/seed-vc  (licenza GPL-3.0)
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import numpy as np
import soundfile as sf

from .audio_io import INTERNAL_SR, load_mono
from .sysinfo import IS_MAC, IS_WIN, app_data_dir, exe_name, no_window_flags

SEEDVC_COMMIT = "51383efd921027683c89e5348211d93ff12ac2a8"  # versione verificata
SEEDVC_URL = f"https://github.com/Plachtaa/seed-vc/archive/{SEEDVC_COMMIT}.zip"
READY_FLAG = ".pronto-ia-v2"

# Solo cio' che serve alla conversione (niente interfaccia web ne' addestramento).
REQUIREMENTS = """\
torch==2.4.1; sys_platform != "darwin" or platform_machine == "arm64"
torchaudio==2.4.1; sys_platform != "darwin" or platform_machine == "arm64"
torch==2.2.2; sys_platform == "darwin" and platform_machine == "x86_64"
torchaudio==2.2.2; sys_platform == "darwin" and platform_machine == "x86_64"
numpy==1.26.4
scipy==1.13.1
librosa==0.10.2
huggingface-hub>=0.28.1,<1.0
munch==4.0.0
einops==0.8.0
transformers==4.46.3
descript-audio-codec==1.0.0
pyyaml
tqdm
matplotlib
onnxruntime
soundfile
accelerate
kokoro>=0.9.4
en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
"""

# Voci integrate: preset di Kokoro-82M (licenza Apache 2.0), scelti tra quelli con il voto
# di qualita' piu' alto. Servono solo come "timbro di riferimento" per Seed-VC: e' Seed-VC
# che fa cantare la tua melodia con quel timbro. Ordine alternato uomo/donna.
BUILTIN_VOICES = [
    ("am_michael", "Michael", "m"), ("af_heart", "Heart", "f"), ("am_fenrir", "Fenrir", "m"),
    ("af_bella", "Bella", "f"), ("bm_george", "George", "m"), ("bf_emma", "Emma", "f"),
    ("am_puck", "Puck", "m"), ("af_nicole", "Nicole", "f"), ("bm_fable", "Fable", "m"),
    ("af_sarah", "Sarah", "f"), ("am_echo", "Echo", "m"), ("af_kore", "Kore", "f"),
]

_REF_TEXT = """Come on everybody, raise your voices and sing with us tonight!
We are here together, loud and proud, and nobody can stop us now.
Hey! One more time, louder than before, let the whole stadium hear us.
We never give up, we stand as one, and we will sing until the morning light."""

_GEN_SCRIPT = r'''
import sys, os
import numpy as np, soundfile as sf
from kokoro import KPipeline
out_dir, ids, text = sys.argv[1], sys.argv[2].split(","), open(sys.argv[3], encoding="utf-8").read()
pipes = {}
for vid in ids:
    lang = vid[0]
    if lang not in pipes:
        pipes[lang] = KPipeline(lang_code=lang)
    parts = []
    for _, _, audio in pipes[lang](text, voice=vid, speed=1.0, split_pattern=r"\n+"):
        a = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
        parts.append(a.astype(np.float32))
        parts.append(np.zeros(int(24000 * 0.25), dtype=np.float32))
    y = np.concatenate(parts)
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.9
    tmp = os.path.join(out_dir, vid + ".tmp.wav")
    sf.write(tmp, y, 24000)
    os.replace(tmp, os.path.join(out_dir, vid + ".wav"))
    print("voce pronta:", vid, flush=True)
'''


QUALITY_STEPS = {"turbo": 4, "veloce": 10, "normale": 10, "alta": 25}  # passaggi di diffusione


class AICancelled(Exception):
    pass


def ai_dir() -> str:
    override = os.environ.get("CORITAILOR_AI_DIR")
    if override:
        return override
    return os.path.join(app_data_dir(), "ai")


def _venv_python() -> str:
    if IS_WIN:
        return os.path.join(ai_dir(), "venv", "Scripts", "python.exe")
    return os.path.join(ai_dir(), "venv", "bin", "python")


def _seedvc_dir() -> str:
    return os.path.join(ai_dir(), "seed-vc")


def is_installed() -> bool:
    return (os.path.exists(os.path.join(ai_dir(), READY_FLAG))
            and os.path.exists(_venv_python())
            and os.path.exists(os.path.join(_seedvc_dir(), "inference.py")))


def _env():
    env = dict(os.environ)
    env.update(
        PYTHONIOENCODING="utf-8",
        PYTORCH_ENABLE_MPS_FALLBACK="1",       # operazioni non supportate su GPU Apple -> CPU
        HF_HOME=os.path.join(ai_dir(), "hf"),
        TOKENIZERS_PARALLELISM="false",
    )
    if IS_MAC:
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + env.get("PATH", "")
    return env


def _run(cmd, log, cancel=None, cwd=None, heartbeat=None, extra_env=None):
    """Esegue un comando mostrando l'output riga per riga; annullabile."""
    log("$ " + " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)))
    env = _env()
    env.update(extra_env or {})
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                            bufsize=1, creationflags=no_window_flags())
    import queue
    import threading

    lines = []
    q: "queue.Queue[str | None]" = queue.Queue()

    def reader():
        for ln in proc.stdout:
            q.put(ln)
        q.put(None)

    threading.Thread(target=reader, daemon=True).start()
    t0 = time.time()
    finished = False
    try:
        while not finished:
            if cancel is not None and cancel():
                proc.terminate()
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise AICancelled()
            try:
                item = q.get(timeout=0.25)
            except queue.Empty:
                item = ""
            while item is not None:
                for ln in item.replace("\r", "\n").split("\n"):
                    if ln.strip():
                        lines.append(ln.rstrip())
                        log(ln.rstrip())
                try:
                    item = q.get_nowait()
                except queue.Empty:
                    break
            if item is None:
                finished = True
            if heartbeat is not None:
                heartbeat(time.time() - t0)
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
    if proc.returncode != 0:
        tail = "\n".join(lines[-15:])
        raise RuntimeError(f"Comando non riuscito (codice {proc.returncode}):\n{tail}")
    return lines


def _download(url, dest, log):
    log(f"Scarico {url}")
    if shutil.which("curl"):
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", dest, url], check=True, env=_env(),
                       stdin=subprocess.DEVNULL, creationflags=no_window_flags())
    else:
        import urllib.request
        urllib.request.urlretrieve(url, dest)


def _uv_cmd(log, cancel=None):
    """Comando per uv. Nell'app installata (PyInstaller) uv e' incluso nell'app: non serve
    nessun Python sul Mac. Da sorgenti si usa `python -m uv`."""
    env_uv = os.environ.get("CORITAILOR_UV")
    cands = [env_uv] if env_uv else []
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        cands += [os.path.join(base, "bin", exe_name("uv")),
                  os.path.join(os.path.dirname(sys.executable), "..", "Resources", "bin", "uv")]
    cands.append(os.path.join(ai_dir(), "bin", exe_name("uv")))
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return [os.path.abspath(c)]
    if not getattr(sys, "frozen", False):
        _run([sys.executable, "-m", "pip", "install", "--no-compile", "--upgrade", "uv"], log, cancel)
        return [sys.executable, "-m", "uv"]
    # app installata senza uv incluso: lo scarico (binario ufficiale di Astral)
    import platform
    import tarfile
    dest = os.path.join(ai_dir(), "bin")
    os.makedirs(dest, exist_ok=True)
    if IS_WIN:
        url = "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip"
        with tempfile.TemporaryDirectory() as td:
            zp = os.path.join(td, "uv.zip")
            _download(url, zp, log)
            with zipfile.ZipFile(zp) as zf:
                name = next(n for n in zf.namelist() if n.endswith("uv.exe"))
                with zf.open(name) as src, open(os.path.join(dest, "uv.exe"), "wb") as out:
                    shutil.copyfileobj(src, out)
        return [os.path.join(dest, "uv.exe")]
    arch = "aarch64" if platform.machine() == "arm64" else "x86_64"
    url = f"https://github.com/astral-sh/uv/releases/latest/download/uv-{arch}-apple-darwin.tar.gz"
    with tempfile.TemporaryDirectory() as td:
        tgz = os.path.join(td, "uv.tar.gz")
        _download(url, tgz, log)
        with tarfile.open(tgz) as t:
            member = next(m for m in t.getmembers() if m.name.endswith("/uv") or m.name == "uv")
            with t.extractfile(member) as src, open(os.path.join(dest, "uv"), "wb") as out:
                shutil.copyfileobj(src, out)
    os.chmod(os.path.join(dest, "uv"), 0o755)
    return [os.path.join(dest, "uv")]


def migrate_legacy():
    """Sposta i dati della vecchia CoroMaker (motore IA ~4 GB, voci) nelle cartelle di CoriTailor."""
    if sys.platform != "darwin" or os.environ.get("CORITAILOR_AI_DIR"):
        return
    old = os.path.expanduser("~/Library/Application Support/CoroMaker")
    new = os.path.expanduser("~/Library/Application Support/CoriTailor")
    for sub in ("ai", "voci-libreria"):
        a, b = os.path.join(old, sub), os.path.join(new, sub)
        if os.path.isdir(a) and not os.path.exists(b):
            try:
                os.makedirs(new, exist_ok=True)
                shutil.move(a, b)
            except Exception:  # noqa: BLE001
                pass


def install(log=print, cancel=None):
    """Installa il motore IA. Ripetibile: riparte da zero se una volta si e' interrotta."""
    base = ai_dir()
    os.makedirs(base, exist_ok=True)
    flag = os.path.join(base, READY_FLAG)
    if os.path.exists(flag):
        os.remove(flag)
    log("1/5  Preparo il gestore di ambienti (uv)...")
    uv = _uv_cmd(log, cancel)

    log("2/5  Installo Python 3.10 per il motore IA...")
    _run(uv + ["python", "install", "3.10"], log, cancel)

    log("3/5  Creo l'ambiente del motore IA...")
    venv = os.path.join(base, "venv")
    if os.path.exists(venv):
        shutil.rmtree(venv)
    _run(uv + ["venv", "--python", "3.10", venv], log, cancel)

    log("4/5  Scarico Seed-VC...")
    with tempfile.TemporaryDirectory() as td:
        src = []
        try:
            z = os.path.join(td, "seedvc.zip")
            _download(SEEDVC_URL, z, log)
            with zipfile.ZipFile(z) as zf:
                zf.extractall(td)
            src = glob.glob(os.path.join(td, "seed-vc-*"))
        except Exception as e:  # noqa: BLE001
            log(f"Download dell'archivio non riuscito ({e}); provo con git...")
        if not src and shutil.which("git"):
            g = os.path.join(td, "seed-vc-git")
            os.makedirs(g)
            _run(["git", "init", "-q"], log, cancel, cwd=g)
            _run(["git", "fetch", "-q", "--depth", "1",
                  "https://github.com/Plachtaa/seed-vc.git", SEEDVC_COMMIT], log, cancel, cwd=g)
            _run(["git", "checkout", "-q", "FETCH_HEAD"], log, cancel, cwd=g)
            shutil.rmtree(os.path.join(g, ".git"), ignore_errors=True)
            src = [g]
        if not src:
            raise RuntimeError("Non riesco a scaricare Seed-VC da GitHub.")
        dst = _seedvc_dir()
        keep = os.path.join(dst, "checkpoints")  # i modelli gia' scaricati si tengono
        tmp_keep = None
        if os.path.isdir(keep):
            tmp_keep = os.path.join(base, "_checkpoints_tmp")
            shutil.move(keep, tmp_keep)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.move(src[0], dst)
        if tmp_keep:
            shutil.move(tmp_keep, keep)

    log("5/5  Installo PyTorch e le librerie (qualche minuto, ~1 GB)...")
    req = os.path.join(base, "requirements-coritailor.txt")
    with open(req, "w", encoding="utf-8") as f:
        f.write(REQUIREMENTS)
    if IS_WIN and shutil.which("nvidia-smi"):
        # PC con scheda video NVIDIA: PyTorch con CUDA, molto piu' veloce del processore
        log("     Scheda video NVIDIA trovata: installo PyTorch per la GPU (~2.5 GB)...")
        try:
            _run(uv + ["pip", "install", "--python", _venv_python(),
                       "--index-url", "https://download.pytorch.org/whl/cu121",
                       "torch==2.4.1+cu121", "torchaudio==2.4.1+cu121"], log, cancel)
        except AICancelled:
            raise
        except Exception as e:  # noqa: BLE001
            log(f"     PyTorch per la GPU non installato ({e}): uso il processore.")
    _run(uv + ["pip", "install", "--python", _venv_python(), "-r", req], log, cancel)

    patch_seedvc()
    with open(flag, "w", encoding="utf-8") as f:
        f.write(SEEDVC_COMMIT)
    log("Motore IA pronto.")


def _sha(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def voices_dir() -> str:
    return os.path.join(ai_dir(), "voci")


def builtin_voice_path(vid: str) -> str:
    return os.path.join(voices_dir(), vid + ".wav")


def ensure_builtin_voices(n: int, log=print, cancel=None, heartbeat=None):
    """Crea (una volta sola) le prime n voci integrate. Ritorna [(percorso, genere, nome)]."""
    chosen = BUILTIN_VOICES[: max(0, min(n, len(BUILTIN_VOICES)))]
    missing = [v for v, _, _ in chosen if not os.path.exists(builtin_voice_path(v))]
    if missing:
        os.makedirs(voices_dir(), exist_ok=True)
        script = os.path.join(ai_dir(), "genera_voci.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(_GEN_SCRIPT)
        txt = os.path.join(ai_dir(), "testo_voci.txt")
        with open(txt, "w", encoding="utf-8") as f:
            f.write(_REF_TEXT)
        log(f"Creo {len(missing)} voci del coro (la prima volta scarica ~330 MB)...")
        _run([_venv_python(), script, voices_dir(), ",".join(missing), txt], log, cancel,
             cwd=ai_dir(), heartbeat=heartbeat)
    out = []
    for v, label, g in chosen:
        if os.path.exists(builtin_voice_path(v)):
            out.append((builtin_voice_path(v), g, label))
    return out


def octave_for(gender: str, source_median_hz: float) -> int:
    """Le donne cantano un'ottava sopra una melodia in registro maschile, e viceversa."""
    if gender == "f" and source_median_hz < 200:
        return 12
    if gender == "m" and source_median_hz > 260:
        return -12
    return 0


PATCH_MARK_V2 = "# coritailor-patch-v2"
PATCH_MARK = "# coromaker-patch-v1"  # nome storico: deve restare uguale (Seed-VC gia' corretto sui Mac)


def patch_seedvc():
    """Corregge Seed-VC per i Mac Apple Silicon (idempotente).
    1) la GPU Apple (MPS) non supporta float64: i dati di intonazione vanno in float32;
    2) con COROMAKER_DEVICE=cpu si forza il processore (ripiego automatico)."""
    import re
    base = _seedvc_dir()
    inf = os.path.join(base, "inference.py")
    s = open(inf, encoding="utf-8").read()
    if PATCH_MARK not in s:
        s = re.sub(r"torch\.from_numpy\(([A-Za-z_0-9]+)\)\.to\(device\)",
                   r"torch.from_numpy(\1).float().to(device)", s)
        s = s.replace("elif torch.backends.mps.is_available():",
                      "elif torch.backends.mps.is_available() and os.environ.get(\"COROMAKER_DEVICE\") != \"cpu\":")
        s = PATCH_MARK + "\n" + s
        open(inf, "w", encoding="utf-8").write(s)
    # v2: con torch 2.4 la GPU Apple non accetta torch.autocast(device_type="mps") -> si saltava
    # sempre sul processore. In float32 l'autocast non serve: su MPS si usa un contesto vuoto.
    # Sul processore Whisper in float16 e' lentissimo: li' si usa float32.
    s = open(inf, encoding="utf-8").read()
    if PATCH_MARK_V2 not in s:
        s = s.replace(
            "with torch.autocast(device_type=device.type, dtype=torch.float16 if fp16 else torch.float32):",
            "with (torch.autocast(device_type=device.type, dtype=torch.float16 if fp16 else torch.float32)"
            " if device.type != \"mps\" else __import__(\"contextlib\").nullcontext()):")
        s = s.replace(
            "WhisperModel.from_pretrained(whisper_name, torch_dtype=torch.float16)",
            "WhisperModel.from_pretrained(whisper_name, torch_dtype=(torch.float32 if device.type == \"cpu\" else torch.float16))")
        s = PATCH_MARK_V2 + "\n" + s
        open(inf, "w", encoding="utf-8").write(s)
    rm = os.path.join(base, "modules", "rmvpe.py")
    if os.path.exists(rm):
        r = open(rm, encoding="utf-8").read()
        if PATCH_MARK not in r:
            r = re.sub(r"torch\.from_numpy\(([A-Za-z_0-9]+)\)\.to\(self\.device\)",
                       r"torch.from_numpy(\1).float().to(self.device)", r)
            r = PATCH_MARK + "\n" + r
            open(rm, "w", encoding="utf-8").write(r)


REF_MAX_S = 6  # Seed-VC elabora riferimento + take insieme: riferimento corto = molto piu' veloce

_BATCH_SCRIPT = r'''
# Converte piu' cantanti caricando i modelli di Seed-VC UNA volta sola (CoriTailor).
import sys, json, os, gc
from argparse import Namespace
jobs = json.load(open(sys.argv[1], encoding="utf-8"))
sys.argv = [sys.argv[0]]
import torch
import inference as I

def ns(j):
    return Namespace(source=j["source"], target=j["target"], output=j["output"],
                     diffusion_steps=int(j["steps"]), length_adjust=1.0, inference_cfg_rate=0.7,
                     f0_condition=True, auto_f0_adjust=False, semi_tone_shift=int(j["semitones"]),
                     checkpoint=None, config=None, fp16=False)

import time
print("DISPOSITIVO", I.device, flush=True)
t0 = time.time()
models = I.load_models(ns(jobs[0]))
I.load_models = lambda args: models
print("MODELLI CARICATI secondi=%.1f" % (time.time() - t0), flush=True)
for i, j in enumerate(jobs):
    print("JOB %d/%d" % (i + 1, len(jobs)), flush=True)
    os.makedirs(j["output"], exist_ok=True)
    t1 = time.time()
    I.main(ns(j))
    print("FATTO %d secondi=%.1f" % (i + 1, time.time() - t1), flush=True)
    gc.collect()
    if I.device.type == "mps":
        torch.mps.empty_cache()
'''


LAST_STATS = {}


def log_path() -> str:
    return os.path.join(ai_dir(), "ultimo-coro.log")


def stats_path() -> str:
    return os.path.join(ai_dir(), "tempi.json")


def last_seconds_per_singer():
    try:
        return float(json.load(open(stats_path(), encoding="utf-8")).get("per_singer", 0)) or None
    except Exception:  # noqa: BLE001
        return None


def convert_many(source: np.ndarray, singers, quality: str = "turbo", log=print,
                 cancel=None, progress=None):
    """Fa cantare `source` (mono 44.1 kHz) a ogni cantante di `singers` = [(ref_path, semitoni)].
    Un solo processo, modelli caricati una volta. Ritorna una lista di array della stessa
    lunghezza di source. progress(k, K, secondi, fase) viene chiamato durante il lavoro."""
    if not is_installed():
        raise RuntimeError("Il motore IA non e' installato.")
    steps = QUALITY_STEPS.get(quality, 4)
    LAST_STATS.clear()
    LAST_STATS.update(device=None, fallback=False, load_s=None, per_job=[], cached=0, steps=steps)
    os.makedirs(ai_dir(), exist_ok=True)
    lp = log_path()
    if os.path.exists(lp) and os.path.getsize(lp) > 400_000:
        os.replace(lp, lp + ".vecchio")
    logf = open(lp, "a", encoding="utf-8")  # si accumula: l'ultima conversione vera non si perde se poi tutto e' in cache
    logf.write("\n===== " + time.strftime("%Y-%m-%d %H:%M:%S") + " =====\n")
    user_log = log

    def log(m):  # noqa: F811  (tutto finisce anche nel registro)
        logf.write(m + "\n")
        logf.flush()
        user_log(m)

    log(f"CoriTailor: {len(singers)} cantanti, qualita' {quality} ({steps} passaggi), riferimento {REF_MAX_S} s")
    try:
        return _convert_many(source, singers, steps, log, cancel, progress)
    finally:
        log(f"STATISTICHE {json.dumps(LAST_STATS)}")
        logf.close()
        if LAST_STATS["per_job"]:
            try:
                json.dump({"per_singer": sum(LAST_STATS["per_job"]) / len(LAST_STATS["per_job"]),
                           "device": LAST_STATS["device"], "steps": steps}, open(stats_path(), "w", encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass


def _convert_many(source, singers, steps, log, cancel, progress):
    cache = os.path.join(ai_dir(), "cache")
    os.makedirs(cache, exist_ok=True)
    K = len(singers)
    results = [None] * K

    with tempfile.TemporaryDirectory() as td:
        src_wav = os.path.join(td, "sorgente.wav")
        sf.write(src_wav, np.asarray(source, dtype=np.float32), INTERNAL_SR, subtype="PCM_24")
        src_sha = _sha(src_wav)
        jobs = []
        for k, (ref_path, semis) in enumerate(singers):
            ref, _ = load_mono(ref_path)
            ref_wav = os.path.join(td, f"rif{k}.wav")
            sf.write(ref_wav, ref[: INTERNAL_SR * REF_MAX_S], INTERNAL_SR, subtype="PCM_24")
            key = hashlib.sha1((src_sha + _sha(ref_wav) + f"|{steps}|{int(semis)}|{REF_MAX_S}|{SEEDVC_COMMIT}").encode()).hexdigest()
            cached = os.path.join(cache, key + ".wav")
            if os.path.exists(cached):
                y, _ = load_mono(cached)
                results[k] = _fit(y, len(source))
                LAST_STATS["cached"] += 1
            else:
                jobs.append(dict(k=k, source=src_wav, target=ref_wav, output=os.path.join(td, f"out{k}"),
                                 steps=steps, semitones=int(semis), cached=cached))
        if not jobs:
            log("Tutti i cantanti erano gia' pronti (cache).")
            return results

        patch_seedvc()
        script = os.path.join(_seedvc_dir(), "coritailor_batch.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(_BATCH_SCRIPT)
        jobs_file = os.path.join(td, "lavori.json")

        def run_jobs(pending, extra_env=None):
            json.dump(pending, open(jobs_file, "w", encoding="utf-8"))
            state = {"job": 0, "phase": "Carico i modelli IA"}

            def log2(line):
                log(line)
                if line.startswith("JOB "):
                    state["job"] = int(line.split()[1].split("/")[0])
                    state["phase"] = "conversione"
                elif line.startswith("DISPOSITIVO"):
                    state["device"] = line.split()[-1]
                    LAST_STATS["device"] = state["device"]
                elif line.startswith("MODELLI CARICATI secondi="):
                    LAST_STATS["load_s"] = float(line.split("=")[-1])
                elif line.startswith("FATTO ") and "secondi=" in line:
                    LAST_STATS["per_job"].append(float(line.split("=")[-1]))

            def beat(sec):
                if progress is not None:
                    done_before = K - len(pending)
                    progress(done_before + max(0, state["job"] - 1), K, sec, state["phase"])

            _run([_venv_python(), script, jobs_file], log2, cancel, cwd=_seedvc_dir(),
                 heartbeat=beat, extra_env=extra_env)
            return state

        try:
            run_jobs(jobs)
        except RuntimeError as e:
            if "MPS" not in str(e) and "mps" not in str(e):
                raise
            pending = [j for j in jobs if not glob.glob(os.path.join(j["output"], "*.wav"))]
            log("La GPU Apple non supporta un passaggio: riprovo sul processore (piu' lento)...")
            LAST_STATS["fallback"] = True
            run_jobs(pending, extra_env={"COROMAKER_DEVICE": "cpu"})

        for j in jobs:
            outs = sorted(glob.glob(os.path.join(j["output"], "*.wav")), key=os.path.getmtime)
            if not outs:
                raise RuntimeError("Seed-VC non ha prodotto il cantante %d." % (j["k"] + 1))
            shutil.copy(outs[-1], j["cached"])
            y, _ = load_mono(j["cached"])
            results[j["k"]] = _fit(y, len(source))
    return results


def convert(source: np.ndarray, ref_path: str, quality: str = "normale", log=print,
            cancel=None, heartbeat=None, semitones: int = 0) -> np.ndarray:
    """Un solo cantante (compatibilita')."""
    prog = None if heartbeat is None else (lambda k, K, sec, ph: heartbeat(sec))
    return convert_many(source, [(ref_path, semitones)], quality, log, cancel, prog)[0]


def _fit(y, n):
    y = np.asarray(y, dtype=np.float32)
    return np.pad(y, (0, max(0, n - len(y))))[:n]


def cache_size_mb() -> float:
    tot = 0
    for root in (os.path.join(ai_dir(), "cache"),):
        for f in glob.glob(os.path.join(root, "*.wav")):
            tot += os.path.getsize(f)
    return tot / 1e6
