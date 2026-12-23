#!/bin/bash
# Prepares a Claude Code cloud session: Python, Node and OCR, ready to test. Does nothing on your own computer.
# Run by .claude/settings.json when a session starts. Safe to run again: it skips what is already there.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/..}" || exit 1
LOG=/tmp/propdocs-setup.log
: > "$LOG"

python_ready() {
  [ -x .venv/bin/python ] || "$(command -v python3.11 || command -v python3)" -m venv .venv || uv venv --seed .venv || return 1
  .venv/bin/python -m pip install -q -r requirements-dev.txt
}
node_ready() { [ node_modules/.package-lock.json -nt package-lock.json ] || npm ci --no-audit --no-fund; }
ocr_ready() { command -v tesseract || { apt-get update && apt-get install -y --no-install-recommends tesseract-ocr; }; }

problems=""
python_ready >> "$LOG" 2>&1 || problems="$problems Python"
node_ready >> "$LOG" 2>&1 || problems="$problems Node"
ocr_ready >> "$LOG" 2>&1 || problems="$problems OCR"

# Commits carry the owner's name, but only in the owner's repository, never in a fork.
if git remote get-url origin 2>/dev/null | grep -qi "jinjizz/entitiymapping-di"; then
  git config user.name jinjizz
  git config user.email shaikhjishan255@gmail.com
fi
[ -z "$CLAUDE_ENV_FILE" ] || echo "export PATH=\"$PWD/.venv/bin:\$PATH\"" >> "$CLAUDE_ENV_FILE"

if [ -n "$problems" ]; then echo "PropDocs setup is incomplete:$problems. See $LOG."; else echo "PropDocs is ready to test."; fi
