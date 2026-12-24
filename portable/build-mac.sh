#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Darwin ]] || { echo 'Run on macOS'; exit 1; }
python -B -m unittest discover -s tests
LOCALAPPDATA="$PWD/build/mac-inputs" python -B portable/mac_models.py
python -m PyInstaller --clean --noconfirm portable/mac.spec
app="dist/PhD Pilot.app"
QT_QPA_PLATFORM=offscreen "$app/Contents/MacOS/PhDPilot" --check
zip="dist/PhD-Pilot-Community-1.3.0-macOS-$(uname -m).zip"
ditto -c -k --sequesterRsrc --keepParent "$app" "$zip"
shasum -a 256 "$zip" > "$zip.sha256"
