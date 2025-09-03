#!/usr/bin/env bash
set -euo pipefail
cd /Users/franciscopena/prueba_xpertgroup
mkdir -p logs
ts="$(date '+%Y-%m-%d_%H-%M-%S')"
log="logs/pytest_${ts}.log"
pytest -q |& tee "$log"
