#!/usr/bin/env bash
# Claude Code Stop hook: run project checks when code changed.
# Exit 2 blocks the stop and feeds stderr back to Claude so it fixes the failures.
set -uo pipefail

cd "$(dirname "$0")/.."

# Second stop in a row: Claude already had one chance to fix; don't loop forever
if grep -q '"stop_hook_active": *true'; then
    exit 0
fi

# Nothing relevant changed (e.g. a Q&A turn): skip the slow checks
if ! git status --porcelain | grep -qE '\.(py|js|css|html)$|pyproject\.toml$|uv\.lock$|package\.json$|bun\.lock$'; then
    exit 0
fi

if ! output=$(./scripts/check.sh 2>&1); then
    echo "scripts/check.sh failed. Fix these before finishing:" >&2
    echo "$output" | tail -60 >&2
    exit 2
fi
