#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if ! command -v pbpaste >/dev/null 2>&1; then
  echo "pbpaste is not available. Copy the OpenAI API key to the clipboard on macOS." >&2
  exit 1
fi

OPENAI_API_KEY="$(pbpaste | tr -d '\r\n')"

case "$OPENAI_API_KEY" in
  sk-* | sk-proj-*) ;;
  *)
    echo "Clipboard does not look like an OpenAI secret key." >&2
    echo "Copy a key that starts with sk- or sk-proj-, then run this script again." >&2
    exit 1
    ;;
esac

export OPENAI_API_KEY
export OPENAI_EYE_PHOTO_ANALYSIS_MODEL="${OPENAI_EYE_PHOTO_ANALYSIS_MODEL:-gpt-5.5}"
export OPENAI_EYE_PHOTO_TIMEOUT_SECONDS="${OPENAI_EYE_PHOTO_TIMEOUT_SECONDS:-90}"
export BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
export BACKEND_PORT="${BACKEND_PORT:-8010}"

.venv/bin/python scripts/init_db.py --skip-demo-data

exec .venv/bin/python -m uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" --reload
