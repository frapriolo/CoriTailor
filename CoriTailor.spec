# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: crea CoriTailor.app su Mac (packaging/build_mac.sh)
# oppure la cartella CoriTailor\ con CoriTailor.exe su Windows (packaging/windows/build_windows.ps1)
import os, sys
sys.path.insert(0, SPECPATH)
from coritailor import __version__

block_cipher = None
IS_WIN = sys.platform.startswith("win")
uv_bin = os.path.join("build_assets", "bin", "uv.exe" if IS_WIN else "uv")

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
if IS_WIN:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="CoriTailor", console=False,
              icon=os.path.join("packaging", "windows", "CoriTailor.ico"))
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="CoriTailor", console=False,
              argv_emulation=False, codesign_identity=None)
coll = COLLECT(exe, a.binaries, a.datas, name="CoriTailor")
if sys.platform == "darwin":
  app = BUNDLE(
      coll,
      name="CoriTailor.app",
      icon="macapp/CoriTailor.icns",
      bundle_identifier="com.coritailor.app",
      version=__version__,
      info_plist={
          "CFBundleName": "Cori//Tailor",
          "CFBundleDisplayName": "Cori//Tailor",
          "NSHumanReadableCopyright": "S.U.C.A. Project",
          "CFBundleShortVersionString": __version__,
          "CFBundleVersion": __version__,
          "LSMinimumSystemVersion": "12.0",
          "NSHighResolutionCapable": True,
          "NSMicrophoneUsageDescription": "Cori//Tailor usa il microfono per registrare le voci dei cantanti nella scheda Voci.",
          "LSApplicationCategoryType": "public.app-category.music",
      },
  )
