#!/usr/bin/env bash
# Run all project checks. Used by the git pre-commit hook; also runnable by hand.
set -euo pipefail

cd "$(dirname "$0")/.."
# uv lives here; PyCharm's commit dialog may not have it on PATH
export PATH="$HOME/.local/bin:$PATH"
# same for Bun
export PATH="$HOME/.bun/bin:$PATH"
command -v bun >/dev/null || { echo "bun not found: install Bun (see README)" >&2; exit 1; }

echo "==> ruff"
uv run ruff check .

echo "==> pyrefly"
uv run pyrefly check

echo "==> django check"
uv run python manage.py check

echo "==> pytest"
# exit 5 = no tests collected; fine until tests are written
uv run pytest -q || [ $? -eq 5 ]

# bun leaves no marker of its own: stamp each install and reinstall when bun.lock is newer
if [ ! -f node_modules/.install-stamp ] || [ bun.lock -nt node_modules/.install-stamp ]; then
    echo "==> bun install"
    bun install --frozen-lockfile
    touch node_modules/.install-stamp
fi

echo "==> vp fmt --check"
bun run --silent test:lint

echo "==> vite build"
bun run --silent build

echo "All checks passed."
