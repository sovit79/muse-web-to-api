#!/bin/bash
# Start Muse web→OpenAI bridge (port 4982) with its dedicated Chromium (CDP 9223).
set -u
cd "${MUSE_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}" || exit 1
bash launch.sh >/dev/null 2>&1 || true
PY="${MUSE_PYTHON:-$(pwd)/venv/bin/python}"
[ -x "$PY" ] || PY="$HOME/.local/share/hyperresearch-venv/bin/python"
exec "$PY" -u "$(pwd)/server.py"
