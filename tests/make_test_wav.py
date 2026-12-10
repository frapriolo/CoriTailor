"""Scrive una voce sintetica di prova (per controllare l'app compilata)."""
import os
import sys

import soundfile as sf

sys.path.insert(0, os.path.dirname(__file__))
from synth import SR, make_voice  # noqa: E402

sf.write(sys.argv[1], make_voice(), SR)
