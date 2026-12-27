#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=============================================================="
echo "      VuShed: Scheduled Daily LoadRunner Cleanup"
echo "=============================================================="
echo ""

python3 app.py --run-scheduled || python app.py --run-scheduled
