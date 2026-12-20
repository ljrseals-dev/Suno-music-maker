#!/usr/bin/env sh
# Offline-safe environment setup. No OS packages or models are downloaded.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON=${PYTHON:-python3}
"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else "Python 3.10 or newer is required")'
if [ ! -d "$ROOT/.venv" ]; then
  "$PYTHON" -m venv "$ROOT/.venv"
fi
"$ROOT/.venv/bin/python" -m pip install --no-deps --editable "$ROOT"
printf '%s\n' "Suno Music Maker core installed in $ROOT/.venv"
printf '%s\n' "Run: $ROOT/.venv/bin/suno-music-maker doctor"
