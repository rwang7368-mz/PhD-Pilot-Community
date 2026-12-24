#!/bin/bash
set -euo pipefail
cd "$1"
name="PhD-Pilot-Community-1.3.1-macOS-universal2.zip"
shasum -a 256 -c "$name.sha256"
target="$(mktemp -d)/测试 universal"
ditto -x -k "$name" "$target"
app="$target/PhD Pilot.app"
main="$app/Contents/MacOS/PhDPilot"
test "$(uname -m)" = "$2"
lipo -archs "$main"
lipo "$main" -verify_arch arm64 x86_64
codesign --verify --strict --deep "$app"
QT_QPA_PLATFORM=offscreen "$main" --check 2>&1 | tee "$target/test.log"
grep -F "Universal 2 selected $2" "$target/test.log"
grep -F 'macOS self-test passed' "$target/test.log"
