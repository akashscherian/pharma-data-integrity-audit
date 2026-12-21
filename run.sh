#!/usr/bin/env bash
# PharmAudit launcher for macOS and Linux. Run: bash run.sh
set -euo pipefail
cd "$(dirname "$0")"

VENV="venv"
URL="http://localhost:5001"

if [ ! -x "$VENV/bin/python" ]; then
  echo "Setting up for the first time (takes about a minute)..."
  python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install --quiet -r requirements.txt
fi

# Open the browser shortly after the server starts, if this machine has an opener.
if command -v open >/dev/null; then
  (sleep 2 && open "$URL") &
elif command -v xdg-open >/dev/null; then
  (sleep 2 && xdg-open "$URL" >/dev/null 2>&1) &
fi

echo "PharmAudit: $URL (Ctrl+C to stop)"
exec "$VENV/bin/python" src/app.py
