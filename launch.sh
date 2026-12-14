#!/bin/bash
# Launch dedicated Chromium for muse.ai bridge on CDP 9223 (does not touch 9222)
set -e
DIR="${MUSE_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
mkdir -p "$DIR/profile"
CHROME="${MUSE_CHROME:-$HOME/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome}"
if curl -s -m 2 -o /dev/null http://127.0.0.1:9223/json/version; then
  echo "already running"; exit 0
fi
nohup "$CHROME" \
  --headless=new \
  --remote-debugging-port=9223 \
  --user-data-dir="$DIR/profile" \
  --no-first-run --no-default-browser-check \
  --disable-blink-features=AutomationControlled \
  --disable-gpu --no-sandbox \
  --window-size=1280,1000 \
  --lang=en-US \
  --user-agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36" \
  about:blank > "$DIR/chrome.log" 2>&1 &
sleep 3
curl -s -m 3 http://127.0.0.1:9223/json/version | head -c 300
