#!/bin/bash
# macOS e Linux: bash avvia.sh   (la prima volta prepara l'ambiente / sets everything up on first run)
cd "$(dirname "$0")" || exit 1
P=$(command -v python3) || { echo "Python 3.10+ : https://www.python.org/downloads/"; exit 1; }
"$P" -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Python 3.10+ : https://www.python.org/downloads/"; exit 1; }
if [ ! -f .venv/pronto ]; then
  "$P" -m venv .venv && .venv/bin/python -m pip install -q --disable-pip-version-check -r requisiti.txt && touch .venv/pronto || exit 1
fi
.venv/bin/python dipiu.py "$@"
