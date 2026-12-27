#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Checkpoint M2 verifier: applies m2.patch and validates M1 + M2 ring scoring (Wave 3 still stub).
set -euo pipefail

PROJECT="${COMPOSE_PROJECT_NAME:-ch17138}"
docker compose -p "${PROJECT}" up -d --wait db >/dev/null
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
WORK=/tmp/ckpt_m2
rm -rf "${WORK}" && mkdir -p "${WORK}"
cp -r /workspace/environment "${WORK}/environment"
cd "${WORK}"
patch -p1 --forward < /checkpoints/m2/m2.patch >/dev/null
export HARBOR_ENV_DIR="${WORK}/environment"
export PYTHONPATH="${WORK}/environment"
pytest -q -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py -k "test_m1_ or test_m2_"
python3 - <<PY
from app.feature_store import parse_ny_local_to_utc
try:
    parse_ny_local_to_utc("2026-11-01T01:30:00", fold=0)
    raise SystemExit("M2 checkpoint unexpectedly implemented Wave 3 DST velocity")
except NotImplementedError:
    print("M2 boundary OK: Wave 3 not yet implemented at M2")
PY
'
