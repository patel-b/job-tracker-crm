#!/bin/bash
# Job Search CRM launcher (Mac & Linux). Double-click it, or run:  ./start.command
# First run: creates a private Python environment and installs Flask (~30 seconds, once).
cd "$(dirname "$0")" || exit 1
PORT="${PORT:-5055}"
URL="http://127.0.0.1:$PORT"

PY="$(command -v python3)"
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  echo "Python 3.9 or newer is needed."
  if [ "$(uname)" = "Darwin" ]; then
    echo "A window from Apple may pop up offering to install it (Command Line Tools). Click Install, then run this again."
    xcode-select --install 2>/dev/null
  else
    echo "Install Python 3 with your package manager, then run this again."
  fi
  read -r -p "Press Enter to close."; exit 1
fi

if [ ! -x .venv/bin/python ] || ! .venv/bin/python -c 'import flask' >/dev/null 2>&1; then
  echo "Setting up (first run only)..."
  rm -rf .venv
  "$PY" -m venv .venv && .venv/bin/python -m pip install -q --upgrade pip && .venv/bin/python -m pip install -q -r requirements.txt \
    || { echo "Setup failed. Check your internet connection and try again."; rm -rf .venv; read -r -p "Press Enter to close."; exit 1; }
fi

open_browser() { if command -v open >/dev/null; then open "$1"; elif command -v xdg-open >/dev/null; then xdg-open "$1"; fi; }

# Already running? Just open it.
if curl -s -o /dev/null "$URL"; then open_browser "$URL"; exit 0; fi

(sleep 1.5; open_browser "$URL") &
PORT="$PORT" exec .venv/bin/python app.py
