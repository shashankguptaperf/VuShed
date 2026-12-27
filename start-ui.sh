#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=============================================================="
echo "      VuShed: LoadRunner Multi-VM Redundant Files Manager"
echo "=============================================================="
echo ""

if ! python3 -c "import flask, paramiko" >/dev/null 2>&1 && ! python -c "import flask, paramiko" >/dev/null 2>&1; then
  echo "[!] Missing required dependencies (Flask / Paramiko)."
  echo "[!] Installing dependencies from requirements.txt..."
  python3 -m pip install -r requirements.txt || python -m pip install -r requirements.txt
fi

echo "Starting Web Server on http://127.0.0.1:5050 ..."
echo ""

if command -v xdg-open >/dev/null 2>&1; then
  (sleep 1 && xdg-open "http://127.0.0.1:5050") &
elif command -v open >/dev/null 2>&1; then
  (sleep 1 && open "http://127.0.0.1:5050") &
fi

python3 app.py || python app.py
