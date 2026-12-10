# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: crea CoriTailor.app (lanciato da packaging/build_mac.sh)
import os, sys
sys.path.insert(0, SPECPATH)
from coritailor import __version__

block_cipher = None
uv_bin = os.path.join("build_assets", "bin", "uv")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[(uv_bin, "bin")] if os.path.exists(uv_bin) else [],
    datas=[("coritailor/assets", "coritailor/assets")],
    # importlib.resources/metadata: usati da scipy dentro moduli compilati, che PyInstaller
    # non vede; con Python 3.9 (strumenti Apple) altrimenti restano fuori e l'app non parte.
    hiddenimports=["sounddevice", "soundfile", "scipy.signal", "scipy.stats",
                   "importlib.resources", "importlib.metadata"],
    excludes=["tkinter", "pkg_resources", "setuptools", "matplotlib", "IPython", "PySide6.QtWebEngineCore", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtPdf"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="CoriTailor", console=False,
          argv_emulation=False, codesign_identity=None)
coll = COLLECT(exe, a.binaries, a.datas, name="CoriTailor")
app = BUNDLE(
    coll,
    name="CoriTailor.app",
    icon="macapp/CoriTailor.icns",
    bundle_identifier="com.coritailor.app",
    version=__version__,
    info_plist={
        "CFBundleName": "CoriTailor",
        "CFBundleDisplayName": "CoriTailor",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSMicrophoneUsageDescription": "CoriTailor usa il microfono per registrare le voci dei cantanti nella scheda Voci.",
        "LSApplicationCategoryType": "public.app-category.music",
    },
)
