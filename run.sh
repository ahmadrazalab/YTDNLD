#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -x "$SCRIPT_DIR/venv/bin/python" ]]; then
    echo "Error: venv not found at $SCRIPT_DIR/venv/bin/python" >&2
    exit 1
fi

exec "$SCRIPT_DIR/venv/bin/python" "$SCRIPT_DIR/download.py" "$@"
