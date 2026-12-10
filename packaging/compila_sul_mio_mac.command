#!/bin/bash
# Compila CoriTailor sul Mac su cui viene lanciato e crea l'installer .pkg.
# Uso: doppio clic, oppure dal Terminale. Ci vogliono circa 10 minuti.
set -e
cd "$(dirname "$0")/.."
echo "== Compilo CoriTailor per questo Mac ($(uname -m)) =="
if ! command -v python3 >/dev/null 2>&1; then
  echo "Serve Python 3: lancia  xcode-select --install  e riprova."; exit 1
fi
export PYTHONIOENCODING=utf-8
rm -rf .venv-build
python3 -m venv .venv-build
source .venv-build/bin/activate
python -m pip install --upgrade pip
# --no-compile evita un bug di pip con il Python 3.9 degli strumenti Apple
python -m pip install --no-compile -r requirements.txt pyinstaller
packaging/build_mac.sh
echo
echo "Fatto! L'installer e' in: $(pwd)/release"
open release
