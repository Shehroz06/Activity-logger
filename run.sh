#!/bin/bash
# Launches Activity Logger from anywhere, without opening VS Code.
# Prefers the project's .venv (has pystray for the system tray icon);
# falls back to plain python3 (app still works, just taskbar-minimizes
# instead of tray-hiding on close) if the venv isn't set up.
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
if [ -x "$DIR/.venv/bin/python" ]; then
    exec "$DIR/.venv/bin/python" -m activity_logger.app
else
    exec python3 -m activity_logger.app
fi
