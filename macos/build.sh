#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
app="${1:-dist}/AgentRail.app"
mkdir -p "$app/Contents/"{MacOS,Resources} build
opt=(-O)
if [ "${DEBUG:-0}" = 1 ]; then opt=(-D DEBUG); fi
swiftc -swift-version 5 -target arm64-apple-macos14.0 "${opt[@]}" macos/src/*.swift -o "$app/Contents/MacOS/AgentRail"
swiftc macos/icon.swift -o build/icon
(cd build && mkdir -p src && ./icon)
cp macos/Info.plist "$app/Contents/"
cp core/*.py build/AppIcon.icns "$app/Contents/Resources/"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
