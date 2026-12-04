#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
workspace=$(mktemp -d)
trap 'rm -rf -- "$workspace"' EXIT
python3 -m venv "$workspace/venv"
"$workspace/venv/bin/python" -m pip --isolated --disable-pip-version-check install --no-cache-dir \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --no-deps \
    -r scripts/test_homebridge_requirements.txt

export HOME="$workspace" XDG_CONFIG_HOME="$workspace/config" XDG_DATA_HOME="$workspace/data"
export XDG_STATE_HOME="$workspace/state" XDG_CACHE_HOME="$workspace/cache" XDG_RUNTIME_DIR="$workspace/runtime"
mkdir -m 700 "$XDG_RUNTIME_DIR"
python="$workspace/venv/bin/python"
"$python" -B -m unittest discover -s plugins/openhomeb/runtime -p 'test_*.py'
"$python" -B -m unittest discover -s scripts -p 'test_companion_http_security.py'
"$python" -B -m unittest discover -s apps/decksmith-studio -p 'test_plugin_lab_client.py'
