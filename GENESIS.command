#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="$HOME/.local/bin:$HOME/.docker/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3.12 >/dev/null || ! command -v npm >/dev/null; then
  echo "GENESIS needs Python 3.12 and Node.js 22.12+ with npm."
  exit 1
fi
python3.12 -m venv .venv
.venv/bin/python -m pip install -q -r requirements-manager.txt
(cd frontend && npm ci --no-audit --no-fund && npm run build)
.venv/bin/python -m manager
