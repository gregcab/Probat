#!/bin/bash
# Build Probat.app for macOS - no administrator rights needed, neither to build nor to run.
# Requires Python 3.10+ from python.org (it includes Tk). Usage: ./build_mac.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -d .venv-mac ]; then
    "$PY" -m venv .venv-mac
fi
source .venv-mac/bin/activate
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --windowed --name Probat \
    --osx-bundle-identifier io.github.gregcab.probat \
    --collect-data docx run_probat.py
# ditto keeps the bundle's symlinks and signature intact (a plain zip would break them).
ditto -c -k --sequesterRsrc --keepParent dist/Probat.app dist/Probat-macos.zip
echo
echo "Done: dist/Probat.app and dist/Probat-macos.zip"
echo "Copy Probat.app into ~/Applications (no admin needed) and open it."
