#!/usr/bin/env bash
# Run the Django and Vite dev servers together; Ctrl-C stops both.
set -euo pipefail

cd "$(dirname "$0")/.."

trap 'kill 0' EXIT
uv run python manage.py runserver &
bun run dev &
wait
