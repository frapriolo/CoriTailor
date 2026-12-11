"""Interfaccia grafica (PySide6)."""
from __future__ import annotations

import os
import sys
import tempfile

import numpy as np
import soundfile as sf
import shutil

from PySide6.QtCore import QElapsedTimer, QObject, QProcess, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QRadioButton, QStackedWidget, QProgressBar, QPushButton, QScrollArea,
    QSlider, QSpinBox, QVBoxLayout, QWidget,
)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    HAVE_AUDIO = True
except Exception:  # pragma: no cover
    HAVE_AUDIO = False

from . import __version__, ai_voices, recorder, voice_library
from .sysinfo import IS_WIN, desktop_dir, system_name
from .audio_io import INTERNAL_SR, load_mono, save_audio
from dataclasses import asdict

from .engine import AI_CHOIR_PRESET, GANG_PRESET, Cancelled, ChoirParams, generate_choir
from . import pitch as _pitch
from .harmony import NOTE_NAMES, STYLES

NOTE_LABELS = {"C": "Do", "C#": "Do#", "D": "Re", "D#": "Re#", "E": "Mi", "F": "Fa",
               "F#": "Fa#", "G": "Sol", "G#": "Sol#", "A": "La", "A#": "La#", "B": "Si"}


INK = "#18181b"
PAPER = "#f3eee4"

STYLE = """
QWidget { color: #18181b; font-size: 13px; }
QLabel#title { font-family: "Bangers"; font-size: 34px; letter-spacing: 2px; color: #18181b; }
QLabel#subtitle { color: #6b6570; font-size: 13px; }
QLabel#muted { color: #6b6570; }
QLabel#cardtitle { font-family: "Bangers"; font-size: 22px; letter-spacing: 1px; }
QFrame#card { background: #fffdf8; border: 2px solid #18181b; border-radius: 12px; }
QFrame#card QLabel#stepnum { background: #18181b; color: #f3eee4; border-radius: 12px;
                             font-weight: 700; font-size: 12px; }
QGroupBox { background: #fffdf8; border: 2px solid #18181b; border-radius: 10px;
            margin-top: 18px; padding: 12px 10px 8px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 1px 8px; background: #e9b949;
                   border: 2px solid #18181b; border-radius: 6px; }
QGroupBox QLabel, QGroupBox QCheckBox { font-weight: 400; }
QPushButton { background: #fffdf8; border: 2px solid #18181b; border-radius: 9px;
              padding: 6px 14px; font-weight: 600; }
QPushButton:hover { background: #f7efdc; }
QPushButton:pressed { background: #efe2c2; }
QPushButton:disabled { color: #a9a3a8; border-color: #cbc5c0; background: #f6f2ea; }
QPushButton#primary { background: #e9b949; border: 2px solid #18181b; border-radius: 10px;
                      font-family: "Bangers"; font-size: 24px; letter-spacing: 1.5px; }
QPushButton#primary:hover { background: #efc65f; }
QPushButton#primary:pressed { background: #ddab35; }
QPushButton#primary:disabled { background: #efe9de; color: #a9a3a8; border-color: #cbc5c0; }
QPushButton#link { background: transparent; border: none; color: #4f5bd5; text-decoration: underline; padding: 2px; }
QPushButton#preset { background: #fffdf8; border: 2px solid #18181b; border-radius: 10px;
                     font-size: 13px; font-weight: 600; padding: 8px; text-align: center; }
QPushButton#preset:hover { background: #f7efdc; }
QPushButton#preset[tint="teal"]:checked { background: #2a9d8f; color: #ffffff; }
QPushButton#preset[tint="coral"]:checked { background: #e4572e; color: #ffffff; }
QPushButton#preset[tint="indigo"]:checked { background: #4f5bd5; color: #ffffff; }
QPushButton#tab { background: #fffdf8; border: 2px solid #18181b; border-radius: 0px; padding: 6px 18px;
                  font-weight: 700; }
QPushButton#tab[pos="first"] { border-top-left-radius: 9px; border-bottom-left-radius: 9px; border-right: 1px solid #18181b; }
QPushButton#tab[pos="last"] { border-top-right-radius: 9px; border-bottom-right-radius: 9px; border-left: 1px solid #18181b; }
QPushButton#tab:checked { background: #18181b; color: #e9b949; }
QPushButton#rec { background: #e4572e; border: 2px solid #18181b; border-radius: 10px; color: white;
                  font-family: "Bangers"; font-size: 22px; letter-spacing: 1.5px; }
QPushButton#rec:hover { background: #ea6a44; }
QPushButton#rec[on="true"] { background: #fffdf8; color: #e4572e; }
QPushButton#rec:disabled { background: #efe9de; color: #a9a3a8; border-color: #cbc5c0; }
QFrame#card QLabel#phrase { font-size: 16px; color: #18181b; background: #fbf4e2;
                            border: 2px solid #18181b; border-radius: 10px; padding: 12px 14px; }
QFrame#card QLabel#rectime { font-size: 18px; font-weight: 700; }
QCheckBox#consent { font-weight: 600; }
QSlider { min-height: 26px; }
QSlider::groove:horizontal { height: 6px; background: #efe7d6; border: 1.5px solid #18181b; border-radius: 4px; }
QSlider::sub-page:horizontal { background: #18181b; border: 1.5px solid #18181b; border-radius: 4px; }
QSlider::handle:horizontal { background: #e9b949; border: 2px solid #18181b; width: 14px; height: 14px;
                             margin: -6px 0; border-radius: 9px; }
QSlider::handle:horizontal:disabled { background: #e4dfe6; border-color: #a9a3a8; }
QProgressBar { background: #efe7d6; border: 1.5px solid #18181b; border-radius: 4px; }
QProgressBar::chunk { background: #e4572e; border-radius: 3px; }
QComboBox, QSpinBox, QLineEdit { background: #fffdf8; border: 2px solid #18181b; border-radius: 8px; padding: 4px 8px; }
QComboBox QAbstractItemView { background: #fffdf8; selection-background-color: #e9b949; selection-color: #18181b; }
QListWidget { background: #fffdf8; border: 2px solid #18181b; border-radius: 10px; }
QListWidget::item { padding: 7px 8px; border-bottom: 1px dashed #d6cfc4; }
QListWidget::item:selected { background: #e9b949; color: #18181b; }
QRadioButton, QCheckBox { spacing: 6px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #18181b; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QToolTip { background: #fffdf8; color: #18181b; border: 1.5px solid #18181b; }
QDialog { background: #f3eee4; }
"""


def app_palette():
    from PySide6.QtGui import QPalette
    pal = QPalette()
    c = {QPalette.Window: PAPER, QPalette.Base: "#fffdf8", QPalette.AlternateBase: "#fbf4e2",
         QPalette.Button: "#fffdf8", QPalette.Text: INK, QPalette.WindowText: INK,
         QPalette.ButtonText: INK, QPalette.Highlight: "#e9b949", QPalette.HighlightedText: INK,
         QPalette.ToolTipBase: "#fffdf8", QPalette.ToolTipText: INK, QPalette.PlaceholderText: "#a9a3a8"}
    for role, col in c.items():
        pal.setColor(role, QColor(col))
    return pal


dark_palette = app_palette  # compatibilita'


def comic_shadow(w, dx=4, dy=4):
    """Ombra piena, senza sfocatura: l'effetto "vignetta"."""
    from PySide6.QtWidgets import QGraphicsDropShadowEffect
    e = QGraphicsDropShadowEffect(w)
    e.setBlurRadius(0)
    e.setOffset(dx, dy)
    e.setColor(QColor(INK))
    w.setGraphicsEffect(e)
    return w


def asset(name):
    base = getattr(sys, "_MEIPASS", None)
    if base and os.path.exists(os.path.join(base, "coritailor", "assets", name)):
        return os.path.join(base, "coritailor", "assets", name)
    return os.path.join(os.path.dirname(__file__), "assets", name)


# ---------------------------------------------------------------- widget d'onda
class WaveformView(QWidget):
    def __init__(self, title: str):
        super().__init__()
        self.title = title
        self.env = None
        self.playhead = None
        self.setMinimumHeight(86)

    def set_audio(self, data):
        if data is None:
            self.env = None
        else:
            mono = np.abs(data if data.ndim == 1 else data.max(axis=1))
            bins = 1200
            step = max(1, len(mono) // bins)
            cut = (len(mono) // step) * step
            self.env = mono[:cut].reshape(-1, step).max(axis=1)
            m = self.env.max()
            if m > 0:
                self.env = self.env / m
        self.playhead = None
        self.update()

    def set_playhead(self, frac):
        self.playhead = frac
        self.update()

    placeholder = "—"
    color = QColor(124, 92, 255)

    def paintEvent(self, _):
        from PySide6.QtGui import QLinearGradient, QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(2, 2, -2, -2)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        p.fillPath(path, QColor("#fbf7ef"))
        p.setPen(QPen(QColor(INK), 2))
        p.drawPath(path)
        if self.env is None:
            p.setPen(QColor("#8a838c"))
            p.drawText(self.rect(), Qt.AlignCenter, self.placeholder)
            return
        w, h = self.width(), self.height()
        mid = h / 2
        amp = (h - 24) / 2
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0.0, QColor("#4f5bd5"))
        g.setColorAt(1.0, QColor("#e4572e"))
        p.setPen(QPen(g, 1))
        n = len(self.env)
        for x in range(12, w - 12):
            v = self.env[min(n - 1, int((x - 12) * n / max(1, w - 24)))]
            p.drawLine(x, int(mid - v * amp), x, int(mid + v * amp))
        if self.playhead is not None:
            p.setPen(QPen(QColor(INK), 3))
            x = 12 + int(self.playhead * (w - 24))
            p.drawLine(x, 6, x, h - 6)


class SliderRow(QWidget):
    def __init__(self, lo, hi, default, step=1.0, fmt="{:.0f}", tip=""):
        super().__init__()
        self.step, self.fmt = step, fmt
        self.s = QSlider(Qt.Horizontal)
        self.s.setRange(int(round(lo / step)), int(round(hi / step)))
        self.s.setValue(int(round(default / step)))
        self.lbl = QLabel()
        self.lbl.setMinimumWidth(64)
        self.lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.s, 1)
        lay.addWidget(self.lbl)
        self.s.valueChanged.connect(self._upd)
        self._upd()
        if tip:
            self.setToolTip(tip)

    def _upd(self):
        self.lbl.setText(self.fmt.format(self.value()))

    def value(self):
        return self.s.value() * self.step


# ---------------------------------------------------------------- thread di generazione
class Worker(QThread):
    progress = Signal(float, str)
    done = Signal(object, object)
    failed = Signal(str)

    def __init__(self, x, params, n_ai=0, ai_quality="normale", use_original=True, extra_takes=None):
        super().__init__()
        self.x, self.params = x, params
        self.n_ai = int(n_ai)
        self.ai_quality = ai_quality
        self.use_original = use_original
        self.extra_takes = list(extra_takes or [])
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        import faulthandler
        import platform
        import time as _t
        self._dlog = None
        self._t0 = _t.time()
        self._last_msg = None
        try:
            os.makedirs(ai_voices.ai_dir(), exist_ok=True)
            lp = engine_log_path()
            if os.path.exists(lp) and os.path.getsize(lp) > 400_000:
                os.replace(lp, lp + ".vecchio")
            self._dlog = open(lp, "a", encoding="utf-8")
            import time as _tt
            self._dlog.write("\n===== " + _tt.strftime("%Y-%m-%d %H:%M:%S") + " =====\n")
            self._dlog.write(f"CoriTailor {__version__} | {system_name()} | {platform.machine()} | "
                             f"Python {platform.python_version()} | {len(self.x) / INTERNAL_SR:.1f} s audio | "
                             f"cantanti IA {self.n_ai} | qualita' {self.ai_quality}\n")
            self._dlog.flush()
            # se qualcosa resta fermo, ogni 45 s scrive dove si trova ogni thread
            faulthandler.dump_traceback_later(45, repeat=True, file=self._dlog)
        except Exception:  # noqa: BLE001
            self._dlog = None
        try:
            self._run()
        finally:
            if self._dlog is not None:
                try:
                    faulthandler.cancel_dump_traceback_later()
                    self._dlog.write(f"[{_t.time() - self._t0:7.1f} s] FINE\n")
                    self._dlog.close()
                except Exception:  # noqa: BLE001
                    pass

    def _emit(self, f, m):
        if self._dlog is not None and m != self._last_msg:
            self._last_msg = m
            try:
                import time as _t
                self._dlog.write(f"[{_t.time() - self._t0:7.1f} s] {m}\n")
                self._dlog.flush()
            except Exception:  # noqa: BLE001
                pass
        self.progress.emit(f, m)

    def _run(self):
        try:
            ai_takes = []
            K = 0
            if self.n_ai > 0:
                # prima le voci registrate nella libreria, poi (se servono) quelle integrate
                lib = voice_library.list_voices()
                # se la libreria ha piu' voci dei cantanti richiesti, a ogni coro se ne pescano alcune a caso
                if len(lib) > self.n_ai:
                    import random
                    lib = random.SystemRandom().sample(lib, self.n_ai)
                singers = [(v["path"], v["gender"], v["name"]) for v in lib[: self.n_ai]]
                missing = self.n_ai - len(singers)
                if missing > 0:
                    def vbeat(sec):
                        m, s_ = divmod(int(sec), 60)
                        self._emit(0.0, f"Creo le voci integrate, {m}:{s_:02d} (solo la prima volta)")
                    singers += ai_voices.ensure_builtin_voices(missing, log=lambda m: None,
                                                               cancel=lambda: self._cancel, heartbeat=vbeat)
                K = len(singers)
                f0, vv = _pitch.estimate_f0(self.x, INTERNAL_SR)
                med = float(np.median(f0[vv])) if vv.any() else 0.0
                first_time = not os.path.isdir(os.path.join(ai_voices.ai_dir(), "seed-vc", "checkpoints"))
                span = 0.8

                def prog(k, KK, sec, phase):
                    m, s_ = divmod(int(sec), 60)
                    if phase != "conversione":
                        extra = " (la prima volta scarica ~2 GB)" if first_time else ""
                        txt = f"Carico i modelli IA{extra}… {m}:{s_:02d}"
                    else:
                        txt = f"Cantante {k + 1} di {KK} ({singers[k][2]}) … {m}:{s_:02d}"
                    self._emit(span * k / max(1, KK), txt)

                ai_takes = ai_voices.convert_many(
                    self.x, [(ref, ai_voices.octave_for(g, med)) for ref, g, _ in singers],
                    self.ai_quality, log=lambda m: None, cancel=lambda: self._cancel, progress=prog)
            else:
                span = 0.0
            takes = ai_takes + self.extra_takes
            out, info = generate_choir(
                self.x, self.params,
                progress=lambda f, m: self._emit(span + (1 - span) * f, m),
                cancel=lambda: self._cancel, takes=takes or None,
                use_original=self.use_original or not takes)
            info["ai_singers"] = K
            info["ai_names"] = [nm for _, _, nm in singers] if K else []
            info["extra_takes"] = len(self.extra_takes)
            info["ai_stats"] = dict(ai_voices.LAST_STATS) if K else None
            self.done.emit(out, info)
        except (Cancelled, ai_voices.AICancelled):
            self.failed.emit("")
        except Exception as e:  # noqa: BLE001
            if self._dlog is not None:
                import traceback
                self._dlog.write(traceback.format_exc())
            self.failed.emit(str(e))


def engine_log_path() -> str:
    return os.path.join(ai_voices.ai_dir(), "ultimo-coro-motore.log")


class InstallWorker(QThread):
    line = Signal(str)
    done = Signal(bool, str)

    def run(self):
        logf = None
        try:
            os.makedirs(ai_voices.ai_dir(), exist_ok=True)
            logf = open(os.path.join(ai_voices.ai_dir(), "installazione-ia.log"), "w", encoding="utf-8")

            def log(m):
                logf.write(m + "\n")
                logf.flush()
                self.line.emit(m)

            ai_voices.install(log=log)
            self.done.emit(True, "")
        except Exception as e:  # noqa: BLE001
            self.done.emit(False, str(e))
        finally:
            if logf:
                logf.close()


# ---------------------------------------------------------------- finestra principale
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"CoriTailor {__version__}")
        self.setAcceptDrops(True)
        self.resize(1160, 700)
        self.setMinimumSize(1000, 640)

        self.x = None
        self.orig_sr = INTERNAL_SR
        self.path = None
        self.result = None
        self.worker = None
        self.tmpdir = tempfile.mkdtemp(prefix="coritailor_")
        self.active_view = None

        # ============ 1 · LA TUA VOCE
        self.btn_open = QPushButton("Scegli un file…")
        self.btn_open.setObjectName("link")
        self.btn_open.clicked.connect(self.open_dialog)
        self.lbl_file = QLabel("Trascina qui la traccia vocale (una voce sola, a secco)")
        self.lbl_file.setObjectName("muted")
        self.lbl_file.setWordWrap(True)
        self.wave_in = WaveformView("")
        self.wave_in.placeholder = "⤓  Trascina qui il file audio"
        self.wave_in.setMinimumHeight(84)
        self.wave_in.setCursor(Qt.PointingHandCursor)
        self.wave_in.mousePressEvent = lambda e: self.open_dialog()
        self.btn_play_in = QPushButton("▶  Ascolta")
        self.btn_play_in.clicked.connect(lambda: self.toggle_play("in"))
        self.extra_takes = []  # [(nome, audio)]
        self.btn_add_takes = QPushButton("＋ Altre take")
        self.btn_add_takes.setToolTip("Altre passate della stessa parte (tue o di altri): "
                                      "il coro suona molto più vero e resta velocissimo")
        self.btn_add_takes.clicked.connect(self.add_takes_dialog)
        self.lbl_takes = QLabel("")
        self.lbl_takes.setObjectName("muted")
        self.btn_clear_takes = QPushButton("✕")
        self.btn_clear_takes.setFixedWidth(36)
        self.btn_clear_takes.setToolTip("Togli le take aggiuntive")
        self.btn_clear_takes.clicked.connect(self.clear_takes)
        c1 = self._card("1", "La tua voce")
        r1 = QHBoxLayout()
        r1.addWidget(self.lbl_file, 1)
        r1.addWidget(self.btn_play_in)
        r1.addWidget(self.btn_open)
        r1b = QHBoxLayout()
        r1b.addWidget(self.btn_add_takes)
        r1b.addWidget(self.lbl_takes, 1)
        r1b.addWidget(self.btn_clear_takes)
        c1.body.addWidget(self.wave_in, 1)
        c1.body.addLayout(r1)
        c1.body.addLayout(r1b)

        # ============ 2 · CHE CORO VUOI?
        self.preset = QComboBox()  # nascosto: lo comandano i tre pulsanti
        self.preset.addItem("Coro morbido", "choir")
        self.preset.addItem("Gang vocal / stadio", "gang")
        self.preset.addItem("Coro IA realistico", "ai")
        self.preset.currentIndexChanged.connect(self.apply_preset)
        self.preset.currentIndexChanged.connect(self._sync_preset_buttons)
        self.preset.setVisible(False)
        self.preset_btns = {}
        pr = QHBoxLayout()
        pr.setSpacing(10)
        for key_, title, sub, tint in (
                ("choir", "Coro naturale", "morbido, compatto", "teal"),
                ("gang", "Gang vocal", "da stadio", "coral"),
                ("ai", "Coro IA", "persone diverse", "indigo")):
            b = QPushButton(f"{title}\n{sub}")
            b.setObjectName("preset")
            b.setProperty("tint", tint)
            b.setCheckable(True)
            b.setMinimumHeight(62)
            b.clicked.connect(lambda _=False, k=key_: self._pick_preset(k))
            self.preset_btns[key_] = b
            pr.addWidget(b)

        self.voices = SliderRow(1, 64, 12, 1, "{:.0f} voci", "Quante voci in tutto nel coro")
        self.voices_spin = QSpinBox()  # tenuto per compatibilita', non mostrato
        self.voices_spin.setRange(1, 64)
        self.voices_spin.setValue(12)
        self.voices.s.valueChanged.connect(lambda v: self.voices_spin.setValue(v))
        self.voices_spin.valueChanged.connect(lambda v: self.voices.s.setValue(v))
        self.voices_spin.setVisible(False)
        self.dry = SliderRow(0, 100, 0, 5, "{:.0f}%", "Quanto si sente la tua voce sopra il coro")
        self.ai_count = SliderRow(1, 12, 3, 1, "{:.0f}",
                                  "Cantanti IA: voci della tua libreria (scelte a caso se sono di più), poi quelle integrate")
        self.ai_count.s.valueChanged.connect(lambda *_: self._sync_preset_buttons()
                                             if hasattr(self, "lbl_ai_hint") else None)

        # banner del motore IA
        self.ai_status = QLabel()
        self.ai_status.setWordWrap(True)
        self.ai_status.setObjectName("muted")
        self.btn_ai_install = QPushButton("Installa il motore IA")
        self.btn_ai_install.clicked.connect(self.install_ai)
        ai_row = QHBoxLayout()
        ai_row.addWidget(self.ai_status, 1)
        ai_row.addWidget(self.btn_ai_install)

        c2 = self._card("2", "Che coro vuoi?")
        c2.body.addLayout(pr)
        f_main = QFormLayout()
        f_main.setHorizontalSpacing(16)
        f_main.setVerticalSpacing(4)
        f_main.addRow("Voci nel coro", self.voices)
        self.lbl_ai_count = QLabel("Cantanti IA")
        f_main.addRow(self.lbl_ai_count, self.ai_count)
        c2.body.addLayout(f_main)
        self.lbl_ai_hint = QLabel("")
        self.lbl_ai_hint.setObjectName("muted")
        self.lbl_ai_hint.setWordWrap(True)
        c2.body.addWidget(self.lbl_ai_hint)
        c2.body.addLayout(ai_row)

        # ============ 3 · GENERA E ASCOLTA
        self.btn_gen = QPushButton("CREA IL CORO!")
        self.btn_gen.setObjectName("primary")
        self.btn_gen.setMinimumHeight(54)
        comic_shadow(self.btn_gen, 3, 3)
        self.btn_gen.clicked.connect(self.generate)
        self.btn_cancel = QPushButton("Annulla")
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_cancel.setVisible(False)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        self.wave_out = WaveformView("")
        self.wave_out.placeholder = "Il coro comparirà qui"
        self.wave_out.setMinimumHeight(150)
        self.btn_play_out = QPushButton("▶  Ascolta il coro")
        self.btn_play_out.clicked.connect(lambda: self.toggle_play("out"))
        self.btn_save = QPushButton("⤓  Salva")
        self.btn_save.clicked.connect(self.save)
        c3 = self._card("3", "Genera e ascolta")
        g_row = QHBoxLayout()
        g_row.addWidget(self.btn_gen, 1)
        g_row.addWidget(self.btn_cancel)
        c3.body.addLayout(g_row)
        c3.body.addWidget(self.bar)
        c3.body.addWidget(self.status)
        c3.body.addWidget(self.wave_out, 1)
        t_row = QHBoxLayout()
        t_row.addWidget(self.btn_play_out)
        t_row.addStretch(1)
        t_row.addWidget(self.btn_save)
        c3.body.addLayout(t_row)

        # ============ IMPOSTAZIONI AVANZATE (pannello a scomparsa)
        self.mode = QComboBox()
        self.mode.addItem("Unisono (stessa melodia)", "unison")
        self.mode.addItem("Armonizzato", "harmony")
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.style = QComboBox()
        self.style.addItem("Triade (terza, quinta, ottave)", "triad")
        self.style.addItem("Terze e ottava sotto", "thirds")
        self.style.addItem("Ottave e quinte (aperto)", "open")
        self.key = QComboBox()
        self.key.addItem("Automatica", "auto")
        for nme in NOTE_NAMES:
            self.key.addItem(f"{NOTE_LABELS[nme]} ({nme})", nme)
        self.scale = QComboBox()
        self.scale.addItem("Automatica", "auto")
        self.scale.addItem("Maggiore", "major")
        self.scale.addItem("Minore", "minor")
        self.harm_level = SliderRow(-12, 0, -3, 1, "{:.0f} dB", "Livello delle armonie rispetto alla melodia")
        self.octave = SliderRow(0, 50, 0, 5, "{:.0f}%", "Quota di voci raddoppiate all'ottava (sopra/sotto)")


        g1 = QGroupBox("Armonie")
        f1 = QFormLayout(g1)
        f1.addRow("Modo", self.mode)
        f1.addRow("Armonie", self.style)
        f1.addRow("Tonalità", self.key)
        f1.addRow("Scala", self.scale)
        f1.addRow("Livello armonie", self.harm_level)
        f1.addRow("Ottave", self.octave)

        self.detune = SliderRow(0, 50, 18, 1, "±{:.0f} cent", "Quanto le voci sono scordate tra loro")
        self.timing = SliderRow(0, 80, 25, 1, "±{:.0f} ms", "Quanto le voci sono sfasate nel tempo")
        self.vibrato = SliderRow(0, 30, 8, 1, "{:.0f} cent", "Vibrato aggiunto a ogni voce")
        self.timbre = SliderRow(0, 8, 3, 0.5, "{:.1f} dB", "Variazione di timbro tra le voci")
        g2 = QGroupBox("Naturalezza")
        f2 = QFormLayout(g2)
        f2.addRow("Intonazione", self.detune)
        f2.addRow("Timing", self.timing)
        f2.addRow("Vibrato", self.vibrato)
        f2.addRow("Timbro", self.timbre)

        self.width_ = SliderRow(0, 100, 80, 5, "{:.0f}%")
        self.rev_mix = SliderRow(0, 100, 0, 5, "{:.0f}%", "Spento di default")
        self.rev_time = SliderRow(0.3, 6.0, 1.8, 0.1, "{:.1f} s")
        g3 = QGroupBox("Spazio")
        f3 = QFormLayout(g3)
        f3.addRow("Larghezza stereo", self.width_)
        f3.addRow("Riverbero", self.rev_mix)
        f3.addRow("Durata riverbero", self.rev_time)
        f3.addRow("Tua voce davanti", self.dry)

        self.formant = SliderRow(0, 100, 0, 5, "{:.0f}%", "Voci diverse: piu' grandi/scure o piu' piccole/chiare, a parita' di nota")
        self.grit = SliderRow(0, 100, 0, 5, "{:.0f}%", "Voce gridata: saturazione e raucedine")
        self.comp = SliderRow(0, 100, 0, 5, "{:.0f}%", "Compressione a muro del coro")
        self.echo = SliderRow(0, 100, 0, 5, "{:.0f}%", "Rimbalzi da stadio")
        self.syll = SliderRow(0, 20, 0, 1, "±{:.0f} ms", "Ogni voce e' avanti/indietro in modo diverso su ogni sillaba")
        self.wobble = SliderRow(0, 40, 0, 1, "{:.0f} cent", "Instabilita' veloce dell'intonazione")
        self.rough = SliderRow(0, 100, 30, 5, "{:.0f}%", "Irregolarita' periodo per periodo: ogni voce ha una sua grana, meno effetto chorus")
        g4 = QGroupBox("Carattere delle voci")
        f4 = QFormLayout(g4)
        f4.addRow("Voci diverse", self.formant)
        f4.addRow("Irregolarità", self.rough)
        f4.addRow("Grinta", self.grit)
        f4.addRow("Compressione", self.comp)
        f4.addRow("Eco stadio", self.echo)
        f4.addRow("Timing sillabe", self.syll)
        f4.addRow("Instabilità", self.wobble)

        # cantanti IA: opzioni avanzate
        self.use_ai = QCheckBox("Usa i cantanti IA")
        self.use_ai.setChecked(True)
        self.ai_list = QListWidget()
        self.ai_list.setMaximumHeight(80)
        self.ai_list.setToolTip("Una voce di riferimento per ogni cantante: 10–25 s, voce sola, pulita")
        b_add = QPushButton("Aggiungi…")
        b_add.clicked.connect(self.add_refs)
        b_del = QPushButton("Rimuovi")
        b_del.clicked.connect(lambda: [self.ai_list.takeItem(self.ai_list.row(i)) for i in self.ai_list.selectedItems()])
        r_ai = QHBoxLayout()
        r_ai.addWidget(b_add)
        r_ai.addWidget(b_del)
        self.ai_quality = QComboBox()
        self.ai_quality.addItem("Turbo (la più veloce)", "turbo")
        self.ai_quality.addItem("Bilanciata", "normale")
        self.ai_quality.addItem("Massima (lenta)", "alta")
        self.ai_quality.setCurrentIndex(0)
        b_diag = QPushButton("Esporta diagnostica sulla Scrivania")
        b_diag.setToolTip("Copia sulla Scrivania il registro dell'ultimo coro IA, da mandare a chi ti aiuta")
        b_diag.clicked.connect(self.export_diagnostics)
        self.include_me = QCheckBox("Raddoppia anche la mia voce nel coro")
        self.include_me.setChecked(True)
        g_ai = QGroupBox("Cantanti IA")
        v_ai = QVBoxLayout(g_ai)
        v_ai.addWidget(self.use_ai)
        q_row = QHBoxLayout()
        q_row.addWidget(QLabel("Qualità"))
        q_row.addWidget(self.ai_quality, 1)
        v_ai.addLayout(q_row)
        v_ai.addWidget(self.include_me)
        v_ai.addWidget(b_diag)
        self.ai_list.setVisible(False)  # sostituita dalla pagina Voci

        self.seed = QSpinBox()
        self.seed.setRange(0, 99999)
        self.seed.setValue(1)
        self.seed.setToolTip("Stesso seed = stesso coro. Cambialo per ottenere un'altra variante.")
        btn_dice = QPushButton("🎲")
        btn_dice.setFixedWidth(40)
        btn_dice.clicked.connect(lambda: self.seed.setValue(int(np.random.randint(0, 99999))))
        seed_row = QHBoxLayout()
        seed_row.addWidget(QLabel("Variante"))
        seed_row.addWidget(self.seed)
        seed_row.addWidget(btn_dice)
        seed_row.addStretch(1)

        self.ai_installer = None

        from PySide6.QtWidgets import QDialog, QGridLayout
        self.adv_dialog = QDialog(self)
        self.adv_dialog.setWindowTitle("Impostazioni avanzate")
        grid = QGridLayout(self.adv_dialog)
        grid.setContentsMargins(18, 10, 18, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        col1 = QVBoxLayout()
        col1.addWidget(g_ai)
        col1.addWidget(g2)
        col1.addStretch(1)
        col2 = QVBoxLayout()
        col2.addWidget(g4)
        col2.addStretch(1)
        col3 = QVBoxLayout()
        col3.addWidget(g1)
        col3.addWidget(g3)
        col3.addLayout(seed_row)
        col3.addStretch(1)
        for i, c_ in enumerate((col1, col2, col3)):
            grid.addLayout(c_, 0, i)
            grid.setColumnStretch(i, 1)
        b_close_adv = QPushButton("Chiudi")
        b_close_adv.setObjectName("primary")
        b_close_adv.setMinimumWidth(140)
        b_close_adv.setDefault(True)
        b_close_adv.clicked.connect(self.adv_dialog.close)
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_row.addWidget(b_close_adv)
        grid.addLayout(close_row, 1, 0, 1, 3)
        self.adv_dialog.setStyleSheet(STYLE)
        self.adv_dialog.setPalette(app_palette())
        self.adv_dialog.resize(1080, 560)

        # ============ intestazione + composizione
        title = QLabel("CORITAILOR")
        title.setObjectName("title")
        subtitle = QLabel("Da una voce sola a un coro intero")
        subtitle.setObjectName("subtitle")
        logo = QLabel()
        from PySide6.QtGui import QPixmap
        pm = QPixmap(asset("logo.png"))
        if not pm.isNull():
            pm = pm.scaled(96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm.setDevicePixelRatio(2.0)
            logo.setPixmap(pm)
        logo.setFixedSize(48, 48)
        self.btn_adv = QPushButton("⚙  Avanzate")
        self.btn_adv.clicked.connect(self._toggle_adv)
        head = QHBoxLayout()
        head.setSpacing(10)
        ht = QVBoxLayout()
        ht.setSpacing(0)
        ht.addWidget(title)
        ht.addWidget(subtitle)
        head.addWidget(logo, 0, Qt.AlignVCenter)
        head.addLayout(ht)
        head.addStretch(1)
        self.tab_btns = {}
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        for i, (key_, label) in enumerate((("coro", "Coro"), ("voci", "Voci"))):
            b = QPushButton(label)
            b.setObjectName("tab")
            b.setProperty("pos", "first" if i == 0 else "last")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key_: self.show_page(k))
            self.tab_btns[key_] = b
            tabs.addWidget(b)
        head.addLayout(tabs)
        head.addSpacing(10)
        head.addWidget(self.btn_adv)

        # due colonne: a sinistra voce + tipo di coro, a destra genera e ascolta
        main = QHBoxLayout()
        main.setSpacing(18)
        main.setContentsMargins(0, 0, 6, 6)  # spazio per le ombre
        lcol = QVBoxLayout()
        lcol.setSpacing(16)
        lcol.addWidget(c1, 1)
        lcol.addWidget(c2, 0)
        main.addLayout(lcol, 11)
        main.addWidget(c3, 9)
        mainw = QWidget()
        mainw.setLayout(main)
        mscroll = QScrollArea()
        mscroll.setWidget(mainw)
        mscroll.setWidgetResizable(True)
        mscroll.setFrameShape(QFrame.NoFrame)
        mscroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.pages = QStackedWidget()
        self.pages.addWidget(mscroll)
        self.pages.addWidget(self._build_voices_page())

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(12)
        root.addLayout(head)
        root.addWidget(self.pages, 1)
        self.setPalette(app_palette())
        self.setAutoFillBackground(False)
        self.setStyleSheet(STYLE)
        self._ai_refresh()
        self._sync_preset_buttons()
        self.show_page("coro")
        self._refresh_library()

        # --- audio
        # Su macOS si usa afplay (incluso nel sistema): affidabile e senza dipendenze.
        # Altrove, QtMultimedia.
        self.player = None
        self.playing = None
        self.afplay = shutil.which("afplay") if sys.platform == "darwin" else None
        self.proc = None
        self.play_files = {}
        self.play_len = 0.0
        self.play_clock = QElapsedTimer()
        self.play_timer = QTimer(self)
        self.play_timer.setInterval(40)
        self.play_timer.timeout.connect(self._tick)
        self.gen_count = 0
        if not self.afplay and HAVE_AUDIO:
            try:
                self.player = QMediaPlayer()
                self.audio_out = QAudioOutput()
                self.player.setAudioOutput(self.audio_out)
                self.player.positionChanged.connect(self._pos)
                self.player.mediaStatusChanged.connect(
                    lambda st: self._play_finished() if st == QMediaPlayer.EndOfMedia else None)
            except Exception:  # noqa: BLE001
                self.player = None
        self.winsound = None
        if IS_WIN:
            try:
                import winsound
                self.winsound = winsound
                self.player = None
            except Exception:  # noqa: BLE001
                self.winsound = None
        self.can_play = bool(self.afplay) or self.winsound is not None or self.player is not None
        if not self.can_play:
            for b in (self.btn_play_in, self.btn_play_out):
                b.setEnabled(False)
                b.setToolTip("Riproduzione non disponibile su questo sistema")

        self._mode_changed()
        self._refresh()

    # --- aspetto
    def _card(self, num, title):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 10, 16, 14)
        lay.setSpacing(8)
        h = QHBoxLayout()
        n = QLabel(num)
        n.setObjectName("stepnum")
        n.setFixedSize(24, 24)
        n.setAlignment(Qt.AlignCenter)
        t = QLabel(title)
        t.setObjectName("cardtitle")
        h.addWidget(n)
        h.addWidget(t)
        h.addStretch(1)
        lay.addLayout(h)
        card.body = lay
        comic_shadow(card)
        return card

    def _pick_preset(self, k):
        self.preset.setCurrentIndex(self.preset.findData(k))
        self._sync_preset_buttons()
        if k == "ai" and not ai_voices.is_installed() and self.ai_installer is None:
            self.install_ai()

    def _toggle_adv(self, *_):
        self.adv_dialog.show()
        self.adv_dialog.raise_()
        self.adv_dialog.activateWindow()

    def paintEvent(self, e):
        # carta color crema con retino a puntini, come nei fumetti stampati
        p = QPainter(self)
        if getattr(self, "_halftone", None) is None:
            from PySide6.QtGui import QPixmap
            tile = QPixmap(28, 28)
            tile.fill(QColor(PAPER))
            tp = QPainter(tile)
            tp.setRenderHint(QPainter.Antialiasing)
            tp.setPen(Qt.NoPen)
            tp.setBrush(QColor(24, 24, 27, 22))
            for (x, y) in ((7, 7), (21, 21)):
                tp.drawEllipse(x - 1.6, y - 1.6, 3.2, 3.2)
            tp.end()
            self._halftone = tile
        p.drawTiledPixmap(self.rect(), self._halftone)
        p.end()

    def _sync_preset_buttons(self, *_):
        cur = self.preset.currentData()
        for k, b in self.preset_btns.items():
            b.setChecked(k == cur)
        ai = cur == "ai"
        self.ai_count.setVisible(ai)
        self.lbl_ai_count.setVisible(ai)
        if hasattr(self, "lbl_ai_hint"):
            n_lib = len(voice_library.list_voices())
            self.lbl_ai_hint.setVisible(ai)
            self.lbl_ai_hint.setText(
                (f"💬 {n_lib} {'voce' if n_lib == 1 else 'voci'} nella tua libreria"
                 + (f": a ogni coro ne scelgo {min(self.ai_count.s.value(), n_lib)} a caso. "
                    if n_lib > self.ai_count.s.value() else ". ") if n_lib else
                 "💬 Libreria vuota: registra qualcuno nella scheda Voci (o uso voci integrate). ")
                + (f"Sul tuo Mac: circa {ai_voices.last_seconds_per_singer():.0f} s per cantante."
                   if ai_voices.last_seconds_per_singer() else "Ogni cantante richiede circa un minuto."))
        if hasattr(self, "ai_status"):
            ok = ai_voices.is_installed()
            self.ai_status.setVisible(ai)
            self.btn_ai_install.setVisible(ai and (not ok or self.ai_installer is not None))

    # --- schede
    def show_page(self, key):
        self.pages.setCurrentIndex(0 if key == "coro" else 1)
        for k, b in self.tab_btns.items():
            b.setChecked(k == key)
        if key == "voci":
            self._refresh_library()
        else:
            self._sync_preset_buttons()

    # --- take aggiuntive
    def add_takes_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Altre take della stessa parte", "",
            "Audio (*.wav *.aif *.aiff *.flac *.mp3 *.ogg *.m4a *.aac *.caf);;Tutti i file (*)")
        if paths:
            self.add_takes(paths)

    def add_takes(self, paths):
        errs = []
        for p_ in paths:
            try:
                a, _ = load_mono(p_)
                self.extra_takes.append((os.path.basename(p_), a))
            except Exception as e:  # noqa: BLE001
                errs.append(f"{os.path.basename(p_)}: {e}")
        if errs:
            QMessageBox.warning(self, "CoriTailor", "Non riesco a leggere:\n" + "\n".join(errs))
        self._refresh()

    def clear_takes(self):
        self.extra_takes = []
        self._refresh()

    # --- pagina Voci (training)
    def _build_voices_page(self):
        self.rec = recorder.Recorder()
        self.rec_audio = None
        self.phrase_idx = 0
        self.rec_timer = QTimer(self)
        self.rec_timer.setInterval(50)
        self.rec_timer.timeout.connect(self._rec_tick)

        # scheda: registra
        cR = self._card("A", "Registra una nuova voce")
        intro = QLabel("Fai leggere questa frase ad alta voce alla persona, con energia, "
                       "a 20–30 cm dal microfono. Servono 10–25 secondi.")
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        self.lbl_phrase = QLabel(voice_library.PHRASES[0])
        self.lbl_phrase.setObjectName("phrase")
        self.lbl_phrase.setWordWrap(True)
        self.lbl_phrase.setTextInteractionFlags(Qt.TextSelectableByMouse)
        b_next = QPushButton("↻  Un'altra frase")
        b_next.setObjectName("link")
        b_next.clicked.connect(self._next_phrase)
        # scelta dell'interfaccia audio e dell'ingresso (es. Fireface 802, ingresso 5)
        self.cmb_in_dev = QComboBox()
        self.cmb_in_dev.setToolTip("Interfaccia audio da cui registrare")
        self.cmb_in_ch = QComboBox()
        self.cmb_in_ch.setToolTip("Ingresso dell'interfaccia (il livello qui sotto si muove con l'ingresso scelto)")
        self.cmb_in_ch.setMinimumWidth(130)
        b_rescan = QPushButton("↻")
        b_rescan.setToolTip("Aggiorna l'elenco (se hai appena collegato un'interfaccia)")
        b_rescan.setFixedWidth(40)
        b_rescan.clicked.connect(lambda: self._fill_input_devices(rescan=True))
        self.cmb_in_dev.currentIndexChanged.connect(self._input_device_changed)
        self.cmb_in_ch.currentIndexChanged.connect(self._save_input_choice)
        self.btn_rec = QPushButton("●  Registra")
        self.btn_rec.setObjectName("rec")
        self.btn_rec.setMinimumHeight(46)
        self.btn_rec.clicked.connect(self.toggle_record)
        self.lbl_rec_time = QLabel("0:00")
        self.lbl_rec_time.setObjectName("rectime")
        self.lbl_rec_time.setFixedWidth(64)
        self.lbl_rec_time.setAlignment(Qt.AlignCenter)
        self.rec_level = QProgressBar()
        self.rec_level.setRange(0, 1000)
        self.rec_level.setTextVisible(False)
        self.rec_level.setFixedHeight(8)
        self.wave_rec = WaveformView("")
        self.wave_rec.placeholder = "La registrazione comparirà qui"
        self.wave_rec.setMinimumHeight(64)
        self.btn_play_rec = QPushButton("▶  Riascolta")
        self.btn_play_rec.clicked.connect(lambda: self.toggle_play("rec"))
        b_import = QPushButton("Importa da file…")
        b_import.setObjectName("link")
        b_import.clicked.connect(self._import_voice_dialog)
        self.lbl_rec_msg = QLabel("")
        self.lbl_rec_msg.setObjectName("muted")
        self.lbl_rec_msg.setWordWrap(True)
        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("Nome della persona (es. Marco)")
        self.rb_m = QRadioButton("Uomo")
        self.rb_f = QRadioButton("Donna")
        self.chk_consent = QCheckBox("Questa persona mi ha dato il consenso a usare la sua voce nei miei cori")
        self.chk_consent.setObjectName("consent")
        self.btn_save_voice = QPushButton("Salva nella libreria")
        self.btn_save_voice.setObjectName("primary")
        self.btn_save_voice.setMinimumHeight(46)
        self.btn_save_voice.clicked.connect(self.save_voice)
        for w_ in (self.ed_name, self.rb_m, self.rb_f, self.chk_consent):
            sig = w_.textChanged if isinstance(w_, QLineEdit) else w_.toggled
            sig.connect(lambda *_: self._refresh_rec_ui())

        ih = QHBoxLayout()
        ih.addWidget(intro, 1)
        ih.addWidget(b_next, 0, Qt.AlignBottom)
        cR.body.addLayout(ih)
        cR.body.addWidget(self.lbl_phrase)
        ir = QHBoxLayout()
        ir.setSpacing(8)
        lbl_in = QLabel("🎙 Ingresso")
        lbl_in.setObjectName("muted")
        ir.addWidget(lbl_in)
        ir.addWidget(self.cmb_in_dev, 1)
        ir.addWidget(self.cmb_in_ch)
        ir.addWidget(b_rescan)
        cR.body.addLayout(ir)
        rr = QHBoxLayout()
        rr.addWidget(self.btn_rec, 1)
        rr.addWidget(self.lbl_rec_time)
        cR.body.addLayout(rr)
        cR.body.addWidget(self.rec_level)
        cR.body.addWidget(self.wave_rec, 1)
        rp = QHBoxLayout()
        rp.addWidget(self.btn_play_rec)
        rp.addWidget(self.lbl_rec_msg, 1)
        rp.addWidget(b_import)
        cR.body.addLayout(rp)
        fr = QHBoxLayout()
        fr.setSpacing(10)
        fr.addWidget(self.ed_name, 1)
        fr.addWidget(self.rb_m)
        fr.addWidget(self.rb_f)
        cR.body.addLayout(fr)
        cR.body.addWidget(self.chk_consent)
        cR.body.addWidget(self.btn_save_voice)
        self._fill_input_devices()
        ok_rec, why = recorder.available()
        if not ok_rec:
            for w_ in (self.cmb_in_dev, self.cmb_in_ch, b_rescan):
                w_.setEnabled(False)
            self.btn_rec.setEnabled(False)
            self.btn_rec.setToolTip(why)
            self.lbl_rec_msg.setText(why + " Puoi importare un file registrato altrove (es. Memo Vocali).")

        # scheda: libreria
        cL = self._card("B", "La tua libreria di voci")
        self.lbl_lib = QLabel("")
        self.lbl_lib.setObjectName("muted")
        self.lbl_lib.setWordWrap(True)
        self.lib_list = QListWidget()
        self.lib_list.setMinimumHeight(120)
        self.lib_list.itemDoubleClicked.connect(lambda *_: self._play_selected_voice())
        b_lp = QPushButton("▶  Ascolta")
        self.btn_play_lib = b_lp
        b_lp.clicked.connect(self._play_selected_voice)
        b_le = QPushButton("✎  Modifica")
        b_le.clicked.connect(self._edit_selected_voice)
        b_ld = QPushButton("🗑  Elimina")
        b_ld.clicked.connect(self._delete_selected_voice)
        lb = QHBoxLayout()
        lb.addWidget(b_lp)
        lb.addWidget(b_le)
        lb.addWidget(b_ld)
        lb.addStretch(1)
        cL.body.addWidget(self.lbl_lib)
        cL.body.addWidget(self.lib_list, 1)
        cL.body.addLayout(lb)

        v = QHBoxLayout()
        v.setSpacing(18)
        v.setContentsMargins(0, 0, 6, 6)
        v.addWidget(cR, 3)
        v.addWidget(cL, 2)
        w = QWidget()
        w.setLayout(v)
        sc = QScrollArea()
        sc.setWidget(w)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._refresh_rec_ui()
        return sc

    def _next_phrase(self):
        self.phrase_idx = (self.phrase_idx + 1) % len(voice_library.PHRASES)
        self.lbl_phrase.setText(voice_library.PHRASES[self.phrase_idx])

    def toggle_record(self):
        if self.rec.recording:
            self._stop_record()
            return
        self.stop()
        try:
            dev = self.cmb_in_dev.currentData()
            self.rec.start(device=None if dev is None else dev["index"],
                           channel=max(0, self.cmb_in_ch.currentIndex()))
        except Exception as e:  # noqa: BLE001
            where = ("Impostazioni → Privacy e sicurezza → Microfono (accesso per le app desktop)" if IS_WIN
                     else "Impostazioni di Sistema → Privacy e sicurezza → Microfono")
            QMessageBox.warning(self, "CoriTailor",
                                f"Non riesco ad aprire l'ingresso scelto:\n{e}\n\nControlla che l'interfaccia sia "
                                f"collegata e in {where} che CoriTailor sia attivo.")
            return
        self.btn_rec.setText("■  Ferma")
        self.btn_rec.setProperty("on", True)
        self.btn_rec.style().unpolish(self.btn_rec)
        self.btn_rec.style().polish(self.btn_rec)
        self.lbl_rec_msg.setText("Sto registrando… leggi la frase.")
        self.rec_timer.start()

    # --- ingresso audio
    def _settings(self):
        from PySide6.QtCore import QSettings
        return QSettings("CoriTailor", "CoriTailor")

    def _fill_input_devices(self, rescan=False):
        if self.rec.recording:
            return
        devs = recorder.input_devices(rescan=rescan)
        st = self._settings()
        want = st.value("input/device", "")
        self.cmb_in_dev.blockSignals(True)
        self.cmb_in_dev.clear()
        pick = 0
        for i, d in enumerate(devs):
            self.cmb_in_dev.addItem(d["label"] + ("  ·  predefinita" if d["default"] else ""), d)
            if d["default"] and not want:
                pick = i
        for i, d in enumerate(devs):
            if want and d["label"] == want:
                pick = i
        if not devs:
            self.cmb_in_dev.addItem("Nessuna interfaccia con ingressi", None)
        self.cmb_in_dev.setCurrentIndex(pick)
        self.cmb_in_dev.blockSignals(False)
        self._input_device_changed(restore=True)

    def _input_device_changed(self, *_, restore=False):
        d = self.cmb_in_dev.currentData()
        n = d["channels"] if d else 1
        st = self._settings()
        self.cmb_in_ch.blockSignals(True)
        self.cmb_in_ch.clear()
        for c in range(n):
            self.cmb_in_ch.addItem(f"Ingresso {c + 1}")
        ch = int(st.value("input/channel", 0) or 0) if restore else 0
        self.cmb_in_ch.setCurrentIndex(min(max(0, ch), n - 1))
        self.cmb_in_ch.setEnabled(n > 1)
        self.cmb_in_ch.blockSignals(False)
        if not restore:
            self._save_input_choice()

    def _save_input_choice(self, *_):
        d = self.cmb_in_dev.currentData()
        if d is None:
            return
        st = self._settings()
        st.setValue("input/device", d["label"])
        st.setValue("input/channel", max(0, self.cmb_in_ch.currentIndex()))

    def _stop_record(self):
        self.rec_timer.stop()
        raw = self.rec.stop()
        self.btn_rec.setText("●  Registra di nuovo")
        self.btn_rec.setProperty("on", False)
        self.btn_rec.style().unpolish(self.btn_rec)
        self.btn_rec.style().polish(self.btn_rec)
        self.rec_level.setValue(0)
        self._set_recording(voice_library.prepare(raw, INTERNAL_SR))

    def _rec_tick(self):
        sec = self.rec.seconds()
        self.lbl_rec_time.setText(f"{int(sec) // 60}:{int(sec) % 60:02d}")
        self.rec_level.setValue(int(min(1.0, self.rec.level()) * 1000))
        if sec >= 30:
            self._stop_record()

    def _set_recording(self, audio):
        self.rec_audio = audio
        self.wave_rec.set_audio(audio if len(audio) else None)
        ok, msg = voice_library.check(audio, INTERNAL_SR)
        self.lbl_rec_msg.setText(("✓ " if ok else "⚠ ") + msg)
        if len(audio):
            self.gen_count += 1
            pth = os.path.join(self.tmpdir, f"registrazione_{self.gen_count}.wav")
            sf.write(pth, audio, INTERNAL_SR, subtype="PCM_16")
            self.play_files["rec"] = (pth, len(audio) / INTERNAL_SR)
        self._refresh_rec_ui()

    def _import_voice_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Importa una voce", "",
            "Audio (*.wav *.aif *.aiff *.flac *.mp3 *.m4a *.ogg *.caf);;Tutti i file (*)")
        if path:
            self.import_voice_file(path)

    def import_voice_file(self, path):
        try:
            x, _ = load_mono(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "CoriTailor", str(e))
            return
        self._set_recording(voice_library.prepare(x, INTERNAL_SR))
        if not self.ed_name.text().strip():
            self.ed_name.setText(os.path.splitext(os.path.basename(path))[0][:30])

    def _refresh_rec_ui(self):
        if not hasattr(self, "btn_save_voice"):
            return
        have = self.rec_audio is not None and len(self.rec_audio) > 0
        good = have and voice_library.check(self.rec_audio, INTERNAL_SR)[0]
        ready = (good and bool(self.ed_name.text().strip())
                 and (self.rb_m.isChecked() or self.rb_f.isChecked()) and self.chk_consent.isChecked())
        self.btn_save_voice.setEnabled(ready)
        self.btn_play_rec.setEnabled(have and getattr(self, "can_play", True))
        if have and not ready and good:
            self.btn_save_voice.setToolTip("Scrivi il nome, scegli Uomo/Donna e conferma il consenso")
        else:
            self.btn_save_voice.setToolTip("")

    def save_voice(self):
        try:
            meta = voice_library.add_voice(self.ed_name.text(), "m" if self.rb_m.isChecked() else "f",
                                           self.rec_audio, INTERNAL_SR, consent=self.chk_consent.isChecked())
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "CoriTailor", str(e))
            return
        self.rec_audio = None
        self.wave_rec.set_audio(None)
        self.ed_name.clear()
        for rb in (self.rb_m, self.rb_f):
            rb.setAutoExclusive(False)
            rb.setChecked(False)
            rb.setAutoExclusive(True)
        self.chk_consent.setChecked(False)
        self.btn_rec.setText("●  Registra")
        self.lbl_rec_time.setText("0:00")
        self.lbl_rec_msg.setText(f"✓ {meta['name']} aggiunto alla libreria.")
        self._next_phrase()
        self._refresh_library()

    def _refresh_library(self):
        if not hasattr(self, "lib_list"):
            return
        voices = voice_library.list_voices()
        self.lib_list.clear()
        for v in voices:
            g = "Uomo" if v.get("gender") == "m" else "Donna"
            it = QListWidgetItem(f"{'♂' if v.get('gender') == 'm' else '♀'}  {v['name']}   ·   {g}   ·   "
                                 f"{v.get('seconds', 0):.0f} s   ·   consenso ✓")
            it.setData(Qt.UserRole, v)
            self.lib_list.addItem(it)
        n = len(voices)
        self.lbl_lib.setText(
            "Nessuna voce ancora: registra qui sopra le persone che vuoi nei tuoi cori." if n == 0 else
            f"{n} {'voce' if n == 1 else 'voci'}. Nel “Coro IA” ogni voce diventa un cantante che canta la tua melodia.")
        self._sync_preset_buttons()

    def _selected_voice(self):
        it = self.lib_list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _play_selected_voice(self):
        v = self._selected_voice()
        if not v:
            return
        if self.playing == "lib" and self.play_files.get("lib", ("",))[0] == v["path"]:
            self.stop()  # stessa voce: il pulsante fa da Stop
            return
        self.play_files["lib"] = (v["path"], v.get("seconds", 10))
        self.play("lib")

    def _edit_selected_voice(self):
        v = self._selected_voice()
        if not v:
            QMessageBox.information(self, "CoriTailor", "Seleziona prima una voce nella lista.")
            return
        from PySide6.QtWidgets import QDialog, QDialogButtonBox
        d = QDialog(self)
        d.setWindowTitle("Modifica voce")
        d.setStyleSheet(STYLE)
        d.setPalette(app_palette())
        lay = QVBoxLayout(d)
        ed = QLineEdit(v["name"])
        rm, rf = QRadioButton("Uomo"), QRadioButton("Donna")
        (rm if v.get("gender") == "m" else rf).setChecked(True)
        f = QFormLayout()
        f.addRow("Nome", ed)
        gr = QHBoxLayout()
        gr.addWidget(rm)
        gr.addWidget(rf)
        gr.addStretch(1)
        f.addRow("Voce", gr)
        lay.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Salva")
        bb.button(QDialogButtonBox.Cancel).setText("Annulla")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        lay.addWidget(bb)
        d.resize(380, 140)
        if d.exec():
            try:
                voice_library.update_voice(v["id"], ed.text(), "m" if rm.isChecked() else "f")
            except Exception as e:  # noqa: BLE001
                QMessageBox.warning(self, "CoriTailor", str(e))
            self._refresh_library()

    def export_diagnostics(self):
        srcs = [p for p in (ai_voices.stats_path(), engine_log_path(), ai_voices.log_path()) if os.path.exists(p)]
        if not srcs:
            QMessageBox.information(self, "CoriTailor", "Non c'è ancora un registro: crea prima un coro.")
            return
        dst = os.path.join(desktop_dir(), "CoriTailor-diagnostica.txt")
        try:
            with open(dst, "w", encoding="utf-8") as out:
                for p in srcs:
                    out.write(f"===== {os.path.basename(p)} =====\n")
                    out.write(open(p, errors="replace", encoding="utf-8").read() + "\n")
            QMessageBox.information(self, "CoriTailor", f"Fatto: trovi il file sulla Scrivania\n{dst}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "CoriTailor", str(e))

    def _delete_selected_voice(self):
        v = self._selected_voice()
        if not v:
            return
        r = QMessageBox.question(self, "CoriTailor", f"Elimino la voce di {v['name']} dalla libreria?\n"
                                 "Il file viene cancellato definitivamente.")
        if r == QMessageBox.Yes:
            self.stop()
            voice_library.remove_voice(v["id"])
            self._refresh_library()

    # --- cantanti IA
    def _ai_refresh(self):
        ok = ai_voices.is_installed()
        busy = self.ai_installer is not None
        if busy:
            pass  # il testo lo aggiorna l'installazione
        elif ok:
            self.ai_status.setText("✓ Motore IA installato: viene usato solo con “Coro IA”.")
        else:
            self.ai_status.setText("Per il “Coro IA” serve il motore IA (una volta sola, ~4 GB).")
        self.btn_ai_install.setVisible(not ok or busy)
        self.btn_ai_install.setEnabled(not busy)
        for w_ in (self.use_ai, self.ai_list, self.ai_quality, self.include_me, self.ai_count):
            w_.setEnabled(ok and not busy)
        if ok and not busy and not getattr(self, "_ai_preset_done", False) and hasattr(self, "preset"):
            self._ai_preset_done = True
            self.preset.setCurrentIndex(self.preset.findData("ai"))

    def install_ai(self):
        r = QMessageBox.question(
            self, "CoriTailor",
            "Installo il motore IA (Python 3.10, PyTorch, Seed-VC, Kokoro): circa 1,5 GB adesso e "
            "~2,5 GB di modelli al primo coro. Serve internet e qualche minuto.\n\nProcedo?")
        if r != QMessageBox.Yes:
            return
        self.ai_installer = InstallWorker()
        self.ai_installer.line.connect(lambda m: self.ai_status.setText(m[-160:]))
        self.ai_installer.done.connect(self._ai_installed)
        self.ai_installer.start()
        self._ai_refresh()

    def _ai_installed(self, ok, err):
        w_, self.ai_installer = self.ai_installer, None
        if w_ is not None:
            w_.wait(2000)
            w_.deleteLater()
        self._ai_refresh()
        if not ok:
            log = os.path.join(ai_voices.ai_dir(), "installazione-ia.log")
            QMessageBox.warning(self, "CoriTailor", f"Installazione del motore IA non riuscita:\n\n{err[-800:]}\n\nDettagli: {log}")
            self.ai_status.setText("Installazione non riuscita: riprova o mandami il file installazione-ia.log.")

    def add_refs(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Voci di riferimento (una per cantante)", "",
            "Audio (*.wav *.aif *.aiff *.flac *.mp3 *.m4a *.ogg);;Tutti i file (*)")
        have = {self.ai_list.item(i).data(Qt.UserRole) for i in range(self.ai_list.count())}
        for p_ in paths:
            if p_ not in have:
                it = self._ref_item(p_)
                self.ai_list.addItem(it)


    def _ref_item(self, path):
        from PySide6.QtWidgets import QListWidgetItem
        it = QListWidgetItem(os.path.basename(path))
        it.setData(Qt.UserRole, path)
        it.setToolTip(path)
        return it

    def ai_on(self):
        return (self.preset.currentData() == "ai" and self.use_ai.isChecked()
                and ai_voices.is_installed())

    def ai_refs(self):
        if not self.ai_on():
            return []
        return [self.ai_list.item(i).data(Qt.UserRole) for i in range(self.ai_list.count())]

    # --- preset
    def apply_preset(self):
        if self.preset.currentData() == "gang":
            P = GANG_PRESET
        elif self.preset.currentData() == "ai":
            P = AI_CHOIR_PRESET
        else:
            P = asdict(ChoirParams())  # valori di default del coro morbido
        self.voices.s.setValue(int(P["voices"]))
        self.mode.setCurrentIndex(0 if P["mode"] == "unison" else 1)
        self.octave.s.setValue(int(round(P["octave_mix"] * 100 / self.octave.step)))
        self.detune.s.setValue(int(P["detune_cents"]))
        self.timing.s.setValue(int(P["timing_ms"]))
        self.vibrato.s.setValue(int(P["vibrato_cents"]))
        self.timbre.s.setValue(int(round(P["timbre_db"] / self.timbre.step)))
        self.width_.s.setValue(int(round(P["stereo_width"] * 100 / self.width_.step)))
        self.rev_mix.s.setValue(int(round(P["reverb_mix"] * 100 / self.rev_mix.step)))
        self.rev_time.s.setValue(int(round(P["reverb_time"] / self.rev_time.step)))
        self.dry.s.setValue(int(round(P["dry_mix"] * 100 / self.dry.step)))
        self.formant.s.setValue(int(round(P["formant_var"] * 100 / self.formant.step)))
        self.grit.s.setValue(int(round(P["grit"] * 100 / self.grit.step)))
        self.comp.s.setValue(int(round(P["compression"] * 100 / self.comp.step)))
        self.echo.s.setValue(int(round(P["echo"] * 100 / self.echo.step)))
        self.syll.s.setValue(int(P["syllable_ms"]))
        self.wobble.s.setValue(int(P["wobble_cents"]))
        self.rough.s.setValue(int(round(P["roughness"] * 100 / self.rough.step)))

    # --- stato dei controlli
    def _mode_changed(self):
        harm = self.mode.currentData() == "harmony"
        for w in (self.style, self.key, self.scale, self.harm_level):
            w.setEnabled(harm)

    def _refresh(self):
        busy = self.worker is not None
        self.btn_gen.setEnabled(self.x is not None and not busy)
        self.btn_cancel.setVisible(busy)
        self.btn_open.setEnabled(not busy)
        n_t = len(getattr(self, "extra_takes", []))
        self.btn_add_takes.setEnabled(self.x is not None and not busy)
        self.lbl_takes.setText("" if not n_t else f"{n_t} take aggiuntiv{'a' if n_t == 1 else 'e'}: "
                               + ", ".join(n for n, _ in self.extra_takes)[:80])
        self.btn_clear_takes.setVisible(n_t > 0 and not busy)
        self.btn_save.setEnabled(self.result is not None and not busy)
        have_player = self.can_play
        self.btn_play_in.setEnabled(have_player and self.x is not None)
        self.btn_play_out.setEnabled(have_player and self.result is not None)

    # --- file
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls()]
        if not urls:
            return
        if self.pages.currentIndex() == 1:
            self.import_voice_file(urls[0])
            return
        self.load(urls[0])            # il primo file e' la tua voce
        if len(urls) > 1:
            self.add_takes(urls[1:])  # gli altri diventano take aggiuntive

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Apri file audio", "",
            "Audio (*.wav *.aif *.aiff *.flac *.mp3 *.ogg *.m4a *.aac *.caf);;Tutti i file (*)")
        if path:
            self.load(path)

    def load(self, path):
        try:
            x, sr = load_mono(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "CoriTailor", str(e))
            return
        self.stop()
        self.x, self.orig_sr, self.path = x, sr, path
        self.result = None
        self.wave_in.set_audio(x)
        self.wave_out.set_audio(None)
        self.gen_count += 1
        orig_wav = os.path.join(self.tmpdir, f"originale_{self.gen_count}.wav")
        sf.write(orig_wav, x, INTERNAL_SR, subtype="PCM_16")
        self.play_files["in"] = (orig_wav, len(x) / INTERNAL_SR)
        self.play_files.pop("out", None)
        self.lbl_file.setText(f"{os.path.basename(path)} — {len(x) / INTERNAL_SR:.1f} s, {sr} Hz")
        self.status.setText("")
        self.bar.setValue(0)
        self._refresh()

    # --- generazione
    def params(self) -> ChoirParams:
        return ChoirParams(
            voices=int(self.voices.value()),
            mode=self.mode.currentData(),
            harmony_style=self.style.currentData(),
            key=self.key.currentData(),
            scale=self.scale.currentData(),
            harmony_level_db=self.harm_level.value(),
            octave_mix=self.octave.value() / 100.0,
            detune_cents=self.detune.value(),
            timing_ms=self.timing.value(),
            vibrato_cents=self.vibrato.value(),
            timbre_db=self.timbre.value(),
            stereo_width=self.width_.value() / 100.0,
            reverb_mix=self.rev_mix.value() / 100.0,
            reverb_time=self.rev_time.value(),
            dry_mix=self.dry.value() / 100.0,
            seed=int(self.seed.value()),
            formant_var=self.formant.value() / 100.0,
            grit=self.grit.value() / 100.0,
            compression=self.comp.value() / 100.0,
            echo=self.echo.value() / 100.0,
            syllable_ms=self.syll.value(),
            wobble_cents=self.wobble.value(),
            roughness=self.rough.value() / 100.0,
        )

    def generate(self):
        if self.x is None:
            return
        self.stop()
        n_ai = int(self.ai_count.value()) if self.ai_on() else 0
        self.worker = Worker(self.x, self.params(), n_ai=n_ai,
                             ai_quality=self.ai_quality.currentData(),
                             use_original=self.include_me.isChecked(),
                             extra_takes=[a for _, a in self.extra_takes])
        self.worker.progress.connect(self._progress)
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._worker_finished)
        self.worker.start()
        self._refresh()

    def _worker_finished(self):
        # il thread e' davvero terminato: ora si puo' rilasciare in sicurezza
        w, self.worker = self.worker, None
        if w is not None:
            w.deleteLater()
        self._refresh()

    def cancel(self):
        if self.worker:
            self.worker.cancel()

    def _progress(self, f, msg):
        self.bar.setValue(int(f * 1000))
        self.status.setText(msg)

    def _done(self, out, info):
        self.result = out
        self.wave_out.set_audio(out)
        self.stop()
        self.gen_count += 1  # nome nuovo a ogni generazione: niente file "vecchi" in cache
        choir_wav = os.path.join(self.tmpdir, f"coro_{self.gen_count}.wav")
        sf.write(choir_wav, np.clip(out, -1, 1), INTERNAL_SR, subtype="PCM_16")
        self.play_files["out"] = (choir_wav, len(out) / INTERNAL_SR)
        txt = f"Coro di {info['voices']} voci generato in {info['elapsed']:.1f} s."
        st = info.get("ai_stats")
        if st:
            dev = {"mps": "GPU Apple", "cpu": "processore", "cuda": "GPU"}.get(str(st.get("device")), "—")
            if st.get("fallback"):
                dev = "processore (la GPU ha dato errore: manda la diagnostica)"
            per = st.get("per_job") or []
            if per:
                txt += (f" IA: {dev}, {sum(per) / len(per):.0f} s per cantante"
                        + (f" + {st['load_s']:.0f} s per caricare i modelli." if st.get("load_s") else "."))
            elif st.get("cached"):
                txt += " IA: cantanti già pronti (memoria), nessuna attesa."
        if info.get("ai_singers") or info.get("extra_takes"):
            txt += (f" Cantanti/take diversi: {info.get('takes', 1)}"
                    f" ({info.get('ai_singers', 0)} IA, {info.get('extra_takes', 0)} take aggiuntive).")
        if info.get("ai_names"):
            txt += " Cantanti scelti: " + ", ".join(info["ai_names"]) + "."
        if info.get("skipped_takes"):
            txt += f" {info['skipped_takes']} take IA saltate (inutilizzabili)."
        if info.get("key"):
            txt += f" Tonalità rilevata: {info['key']}."
        self.status.setText(txt)
        self.bar.setValue(1000)

    def _failed(self, msg):
        self.bar.setValue(0)
        self.status.setText("Annullato." if not msg else "Errore: " + msg)
        if msg:
            QMessageBox.warning(self, "CoriTailor", msg)

    # --- salvataggio
    def save(self):
        if self.result is None:
            return
        base = os.path.splitext(os.path.basename(self.path or "voce"))[0] + "_coro.wav"
        start = os.path.join(os.path.dirname(self.path or ""), base)
        path, _ = QFileDialog.getSaveFileName(
            self, "Salva il coro", start, "WAV 24 bit (*.wav);;FLAC (*.flac);;AIFF (*.aiff)")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".wav"
        try:
            save_audio(path, self.result, INTERNAL_SR, self.orig_sr)
            self.status.setText(f"Salvato: {path}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "CoriTailor", f"Salvataggio non riuscito: {e}")

    # --- riproduzione: ogni pulsante "Ascolta" diventa "Stop" mentre suona
    playing = None
    PLAY_LABELS = {"in": "▶  Ascolta", "out": "▶  Ascolta il coro", "rec": "▶  Riascolta", "lib": "▶  Ascolta"}

    def _play_button(self, which):
        return {"in": getattr(self, "btn_play_in", None), "out": getattr(self, "btn_play_out", None),
                "rec": getattr(self, "btn_play_rec", None), "lib": getattr(self, "btn_play_lib", None)}.get(which)

    def _set_playing(self, which):
        self.playing = which
        for k, label in self.PLAY_LABELS.items():
            b = self._play_button(k)
            if b is not None:
                b.setText("■  Stop" if k == which else label)

    def toggle_play(self, which):
        if self.playing == which:
            self.stop()
        else:
            self.play(which)

    def play(self, which):
        if which not in self.play_files:
            return
        path, length = self.play_files[which]
        if not os.path.exists(path):
            return
        self.stop()
        self.active_view = {"in": self.wave_in, "out": self.wave_out,
                            "rec": getattr(self, "wave_rec", None)}.get(which)
        self._set_playing(which)
        if getattr(self, "winsound", None) is not None:
            self.winsound.PlaySound(path, self.winsound.SND_FILENAME | self.winsound.SND_ASYNC)
            self.play_len = length
            self.play_clock.start()
            self.play_timer.start()
            self.status.setText("In ascolto: " + ("voce originale" if which == "in" else "coro"))
        elif self.afplay:
            self.proc = QProcess(self)
            self.proc.finished.connect(self._play_finished)
            self.proc.start(self.afplay, [path])
            self.play_len = length
            self.play_clock.start()
            self.play_timer.start()
            self.status.setText("In ascolto: " + ("voce originale" if which == "in" else "coro"))
        elif self.player is not None:
            self.player.setSource(QUrl.fromLocalFile(path))
            self.player.play()

    def _tick(self):
        if getattr(self, "winsound", None) is not None and self.play_len > 0 and \
                self.play_clock.elapsed() / 1000.0 >= self.play_len:
            self._play_finished()
            return
        if self.active_view is not None and self.play_len > 0:
            self.active_view.set_playhead(min(1.0, self.play_clock.elapsed() / 1000.0 / self.play_len))

    def _play_finished(self, *_):
        self.play_timer.stop()
        self._set_playing(None)
        for w in (self.wave_in, self.wave_out, getattr(self, "wave_rec", None)):
            if w is not None:
                w.set_playhead(None)

    def stop(self):
        self.play_timer.stop()
        self._set_playing(None)
        if getattr(self, "winsound", None) is not None:
            try:
                self.winsound.PlaySound(None, 0)
            except Exception:  # noqa: BLE001
                pass
        if self.proc is not None:
            try:
                self.proc.finished.disconnect(self._play_finished)
            except Exception:  # noqa: BLE001
                pass
            if self.proc.state() != QProcess.NotRunning:
                self.proc.kill()
                self.proc.waitForFinished(1000)
            self.proc = None
        if self.player is not None:
            self.player.stop()
        for w in (self.wave_in, self.wave_out, getattr(self, "wave_rec", None)):
            if w is not None:
                w.set_playhead(None)

    def _pos(self, ms):
        d = self.player.duration()
        if self.active_view is not None and d > 0:
            self.active_view.set_playhead(ms / d)

    def closeEvent(self, e):
        if getattr(self, "rec", None) is not None and self.rec.recording:
            self.rec_timer.stop()
            self.rec.stop()
        self.stop()
        if self.worker:
            self.worker.cancel()
            self.worker.wait(3000)
        super().closeEvent(e)


def load_fonts():
    """Font dei titoli (lettering da fumetto). Il testo usa il font di sistema del Mac."""
    from PySide6.QtGui import QFontDatabase
    QFontDatabase.addApplicationFont(asset("Bangers.ttf"))


def run(argv=None):
    from PySide6.QtGui import QFontDatabase, QFont, QIcon
    ai_voices.migrate_legacy()
    app = QApplication(argv or sys.argv)
    app.setApplicationName("CoriTailor")
    app.setApplicationDisplayName("CoriTailor")
    app.setStyle("Fusion")
    app.setPalette(app_palette())
    load_fonts()
    ico = asset("logo.png")
    if os.path.exists(ico):
        app.setWindowIcon(QIcon(ico))
    w = MainWindow()
    w.show()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[-1]):
        w.load(sys.argv[-1])
    return app.exec()
