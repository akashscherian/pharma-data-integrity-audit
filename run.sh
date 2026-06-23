#!/bin/bash
# PharmAudit — Mac launcher
# Double-click this file or run: bash run.sh

set -e
cd "$(dirname "$0")"

PYTHON="arch -arm64 /usr/local/bin/python3"
VENV="venv"

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV" ]; then
  echo "Setting up for the first time (takes ~1 min)..."
  arch -arm64 /usr/local/bin/python3 -m venv "$VENV"
  arch -arm64 "$VENV/bin/pip" install --quiet -r requirements.txt
  arch -arm64 "$VENV/bin/pip" install --quiet openai
  echo "Setup complete."
fi

# Open browser after 2 seconds
(sleep 2 && open http://localhost:5001) &

echo ""
echo "  PharmAudit is starting..."
echo "  Opening http://localhost:5001 in your browser"
echo "  Press Ctrl+C to stop"
echo ""

arch -arm64 "$VENV/bin/python" src/app.py
