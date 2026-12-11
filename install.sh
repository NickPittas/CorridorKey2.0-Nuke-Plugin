#!/usr/bin/env bash
set -euo pipefail

plugin_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo "This installer requires x86-64 Linux." >&2
    exit 1
fi

script=install.py
if [[ ${1:-} == --check ]]; then
    script=check_env.py
    shift
fi

if command -v python3.12 >/dev/null 2>&1; then
    exec python3.12 "$plugin_dir/$script" "$@"
fi
if command -v uv >/dev/null 2>&1; then
    exec uv run --no-project --python 3.12 "$plugin_dir/$script" "$@"
fi

echo "Install Python 3.12 with venv support, or install uv, then rerun ./install.sh." >&2
exit 1
