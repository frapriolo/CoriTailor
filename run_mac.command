#!/bin/bash
# Doppio clic per avviare CoriTailor senza compilare nulla.
# La prima volta crea un ambiente Python locale (serve internet, ~2 minuti).
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8
export LC_ALL=en_US.UTF-8

if ! command -v python3 >/dev/null 2>&1; then
  osascript -e 'display dialog "Serve Python 3. Installalo da python.org (o con: xcode-select --install) e riprova." buttons {"OK"}'
  exit 1
fi

# l'ambiente e' considerato pronto solo se l'installazione e' arrivata in fondo
if [ ! -f .venv/.coromaker_ready ]; then
  rm -rf .venv
  python3 -m venv .venv || exit 1
  source .venv/bin/activate
  pip install --upgrade pip
  # --no-compile evita un bug di pip con il Python 3.9 degli strumenti Apple
  pip install --no-compile -r requirements.txt || { echo "Installazione non riuscita."; exit 1; }
  touch .venv/.coromaker_ready
else
  source .venv/bin/activate
fi

python main.py "$@"
