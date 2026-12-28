#!/bin/sh
# Mac and Linux. Windows uses rankdesk.bat.
cd "$(dirname "$0")" || exit 1
PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh || exit 1
exec uv run --script app/app.py "$@"
