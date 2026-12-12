"""Temi grafici di CoriTailor: stessi widget, colori diversi."""
from __future__ import annotations

from string import Template

# token: bg finestra, card, field (campi/liste), line (contorni), text, muted, accent (giallo),
# on_accent (testo sul giallo), hover, pressed, groove (binari slider), dis_* (disattivati),
# phrase (box frase), wave_bg, dot (retino di sfondo, rgba), shadow, coral/teal/indigo, link,
# tab_on_bg/tab_on_fg, step_bg/step_fg, sep (separatori lista)
THEMES = {
    "chiaro": dict(
        bg="#f3eee4", card="#fffdf8", field="#fffdf8", line="#18181b", text="#18181b", muted="#6b6570",
        accent="#e9b949", accent_hover="#efc65f", accent_pressed="#ddab35", on_accent="#18181b",
        hover="#f7efdc", pressed="#efe2c2", groove="#efe7d6", sub="#18181b",
        dis_text="#a9a3a8", dis_line="#cbc5c0", dis_bg="#f6f2ea", phrase="#fbf4e2", wave_bg="#fbf7ef",
        wave_a="#4f5bd5", wave_b="#e4572e", dot="24,24,27,22", shadow="#18181b",
        coral="#e4572e", teal="#2a9d8f", indigo="#4f5bd5", link="#4f5bd5",
        tab_on_bg="#18181b", tab_on_fg="#e9b949", step_bg="#18181b", step_fg="#f3eee4", sep="#d6cfc4",
        ghost="#8a838c"),
    # A: fumetto al negativo - fondo inchiostro, contorni color carta, ombre nere piene
    "notte": dict(
        bg="#111116", card="#1d1d25", field="#26262f", line="#efe6d2", text="#f3eee4", muted="#a39cab",
        accent="#f2c14e", accent_hover="#f6cf6c", accent_pressed="#e0ad35", on_accent="#111116",
        hover="#2b2b36", pressed="#34343f", groove="#2e2e38", sub="#f2c14e",
        dis_text="#5d5866", dis_line="#3d3b45", dis_bg="#1a1a21", phrase="#272330", wave_bg="#17171e",
        wave_a="#7c86ff", wave_b="#ff6a3d", dot="243,238,228,14", shadow="#000000",
        coral="#ff6a3d", teal="#2fb5a3", indigo="#6a74f0", link="#9aa3ff",
        tab_on_bg="#f2c14e", tab_on_fg="#111116", step_bg="#f2c14e", step_fg="#111116", sep="#34323c",
        ghost="#6f6a78"),
    # B: studio - grafite da DAW, contorni sottili, fumetto solo nei titoli
    "studio": dict(
        bg="#1a1c21", card="#23262d", field="#2b2f37", line="#3b404b", text="#e8e6e3", muted="#8d929c",
        accent="#e9b949", accent_hover="#efc65f", accent_pressed="#d6a436", on_accent="#1a1c21",
        hover="#2f333c", pressed="#383d47", groove="#2f333c", sub="#e9b949",
        dis_text="#5c616b", dis_line="#30343c", dis_bg="#202329", phrase="#2a2d35", wave_bg="#1d2025",
        wave_a="#5b8cff", wave_b="#ff7a45", dot="255,255,255,0", shadow="#0d0e11",
        coral="#e85d3a", teal="#27a392", indigo="#5865e0", link="#8fa8ff",
        tab_on_bg="#e9b949", tab_on_fg="#1a1c21", step_bg="#3b404b", step_fg="#e9b949", sep="#30343c",
        ghost="#6b707a"),
    # C: pop notturno - blu inchiostro, contorni neri spessi, giallo e magenta da copertina
    "pop": dict(
        bg="#151a3a", card="#1f2552", field="#28306a", line="#05061a", text="#f6f1e7", muted="#aab0d6",
        accent="#ffd23f", accent_hover="#ffdc66", accent_pressed="#f0c020", on_accent="#05061a",
        hover="#2a3270", pressed="#333c80", groove="#121633", sub="#ff4fa3",
        dis_text="#6a70a0", dis_line="#2c3366", dis_bg="#1a2048", phrase="#262d62", wave_bg="#181d45",
        wave_a="#3ee0d0", wave_b="#ff4fa3", dot="255,210,63,18", shadow="#05061a",
        coral="#ff4f5e", teal="#1fc8b4", indigo="#7a5cff", link="#7fe8dd",
        tab_on_bg="#ffd23f", tab_on_fg="#05061a", step_bg="#ffd23f", step_fg="#05061a", sep="#323a78",
        ghost="#7f86b8"),
}
THEME_LABELS = {"notte": "Notte", "studio": "Studio", "pop": "Pop notturno", "chiaro": "Chiaro"}

# spessore dei contorni per tema (lo "studio" e' piu' sobrio)
_BORDER = {"studio": "1px", "chiaro": "2px", "notte": "2px", "pop": "2px"}

STYLE_TEMPLATE = Template("""
QWidget { color: $text; font-size: 13px; }
QLabel#title { font-family: "Bangers"; font-size: 34px; letter-spacing: 2px; color: $text; }
QLabel#brand { color: $accent; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#subtitle { color: $muted; font-size: 13px; }
QLabel#muted { color: $muted; }
QLabel#cardtitle { font-family: "Bangers"; font-size: 22px; letter-spacing: 1px; color: $text; }
QFrame#card { background: $card; border: $bw solid $line; border-radius: 12px; }
QFrame#card QLabel#stepnum { background: $step_bg; color: $step_fg; border-radius: 12px;
                             font-weight: 700; font-size: 12px; }
QGroupBox { background: $card; border: $bw solid $line; border-radius: 10px;
            margin-top: 18px; padding: 12px 10px 8px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 1px 8px; background: $accent; color: $on_accent;
                   border: $bw solid $line; border-radius: 6px; }
QGroupBox QLabel, QGroupBox QCheckBox { font-weight: 400; }
QPushButton { background: $field; color: $text; border: $bw solid $line; border-radius: 9px;
              padding: 6px 14px; font-weight: 600; }
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton:disabled { color: $dis_text; border-color: $dis_line; background: $dis_bg; }
QPushButton#primary { background: $accent; color: $on_accent; border: $bw solid $line; border-radius: 10px;
                      font-family: "Bangers"; font-size: 24px; letter-spacing: 1.5px; }
QPushButton#primary:hover { background: $accent_hover; }
QPushButton#primary:pressed { background: $accent_pressed; }
QPushButton#primary:disabled { background: $dis_bg; color: $dis_text; border-color: $dis_line; }
QPushButton#link { background: transparent; border: none; color: $link; text-decoration: underline; padding: 2px; }
QPushButton#preset { background: $field; border: $bw solid $line; border-radius: 10px;
                     font-size: 13px; font-weight: 600; padding: 8px; text-align: center; }
QPushButton#preset:hover { background: $hover; }
QPushButton#preset[tint="teal"]:checked { background: $teal; color: #ffffff; }
QPushButton#preset[tint="coral"]:checked { background: $coral; color: #ffffff; }
QPushButton#preset[tint="indigo"]:checked { background: $indigo; color: #ffffff; }
QPushButton#tab { background: $field; border: $bw solid $line; border-radius: 0px; padding: 6px 18px;
                  font-weight: 700; }
QPushButton#tab[pos="first"] { border-top-left-radius: 9px; border-bottom-left-radius: 9px; border-right: 1px solid $line; }
QPushButton#tab[pos="last"] { border-top-right-radius: 9px; border-bottom-right-radius: 9px; border-left: 1px solid $line; }
QPushButton#tab:checked { background: $tab_on_bg; color: $tab_on_fg; }
QPushButton#rec { background: $coral; border: $bw solid $line; border-radius: 10px; color: white;
                  font-family: "Bangers"; font-size: 22px; letter-spacing: 1.5px; }
QPushButton#rec:hover { background: $coral; }
QPushButton#rec[on="true"] { background: $field; color: $coral; }
QPushButton#rec:disabled { background: $dis_bg; color: $dis_text; border-color: $dis_line; }
QFrame#card QLabel#phrase { font-size: 16px; color: $text; background: $phrase;
                            border: $bw solid $line; border-radius: 10px; padding: 12px 14px; }
QFrame#card QLabel#rectime { font-size: 18px; font-weight: 700; }
QCheckBox#consent { font-weight: 600; }
QSlider { min-height: 26px; }
QSlider::groove:horizontal { height: 6px; background: $groove; border: 1.5px solid $line; border-radius: 4px; }
QSlider::sub-page:horizontal { background: $sub; border: 1.5px solid $line; border-radius: 4px; }
QSlider::handle:horizontal { background: $accent; border: 2px solid $line; width: 14px; height: 14px;
                             margin: -6px 0; border-radius: 9px; }
QSlider::handle:horizontal:disabled { background: $dis_bg; border-color: $dis_text; }
QProgressBar { background: $groove; border: 1.5px solid $line; border-radius: 4px; }
QProgressBar::chunk { background: $coral; border-radius: 3px; }
QComboBox, QSpinBox, QLineEdit { background: $field; color: $text; border: $bw solid $line; border-radius: 8px; padding: 4px 8px; }
QComboBox QAbstractItemView { background: $field; color: $text; selection-background-color: $accent; selection-color: $on_accent; }
QListWidget { background: $field; color: $text; border: $bw solid $line; border-radius: 10px; }
QListWidget::item { padding: 7px 8px; border-bottom: 1px dashed $sep; }
QListWidget::item:selected { background: $accent; color: $on_accent; }
QRadioButton, QCheckBox { spacing: 6px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: $line; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QToolTip { background: $field; color: $text; border: 1.5px solid $line; }
QDialog { background: $bg; }
""")

CURRENT = "pop"
T = dict(THEMES[CURRENT])


def set_theme(name: str):
    global CURRENT
    if name not in THEMES:
        name = "pop"
    CURRENT = name
    T.clear()
    T.update(THEMES[name])


def style() -> str:
    return STYLE_TEMPLATE.substitute(T, bw=_BORDER.get(CURRENT, "2px"))


def dot_rgba():
    return tuple(int(v) for v in T["dot"].split(","))
