#!/usr/bin/env bash
set -euo pipefail
echo "[*] SocketAI installer"

# 1. Python
if ! command -v python3 >/dev/null 2>&1; then
  echo "[!] python3 not found. Install Python 3.10+ first."; exit 1
fi
PYV=$(python3 -c 'import sys;print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "[ok] python $PYV"

# 2. Docker
if ! command -v docker >/dev/null 2>&1; then
  echo "[!] docker not found. Install Docker Desktop / engine, then re-run."; exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "[!] docker daemon not running. Start Docker Desktop / dockerd, then re-run."; exit 1
fi

# 3. pipx via python -m (PATH-safe)
echo "[*] ensuring pipx is installed..."
python3 -m pip install --user --upgrade pipx >/dev/null
python3 -m pipx ensurepath >/dev/null
export PATH="$HOME/.local/bin:$PATH"

# 4. Install CLI
HERE="$(cd "$(dirname "$0")" && pwd)"
echo "[*] installing socketai CLI from $HERE/socketai-cli"
python3 -m pipx install --force "$HERE/socketai-cli"

# 5. Configure stack dir
"$HOME/.local/bin/socketai" config --stack-dir "$HERE" 2>/dev/null \
  || socketai config --stack-dir "$HERE" 2>/dev/null \
  || echo "[!] could not run socketai automatically. After 'source ~/.bashrc', run: socketai config --stack-dir \"$HERE\""

echo "[ok] installed."
echo
echo "Open a NEW terminal (or run 'source ~/.bashrc'), then:"
echo "  socketai start          # bring up the stack"
echo "  socketai                # interactive chat"