#!/usr/bin/env bash
# Casino Tycoon — Operator Demo v1: unit/integration tests + live browser E2E (loopback only).
set -euo pipefail
cd "$(dirname "$0")"
echo "== unit + API tests"
python3 -m unittest discover -s tests -p 'test_*.py' -v
echo "== live browser E2E (headless Chromium, 127.0.0.1)"
python3 tests/e2e_browser.py "$@"
echo "== Pass 9 live browser E2E (Customize, top bar, steady floor, aisles; temp saves/exports)"
python3 tests/e2e_pass9.py "$@"
echo "== additional browser E2E (reports, history, patron anchors and HUD artwork)"
python3 tests/e2e_restored.py "$@"
