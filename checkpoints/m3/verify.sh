#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Checkpoint M3 verifier: applies m3.patch and validates M1-M3 (Wave 4 DEK erasure still stub).
set -euo pipefail

PROJECT="${COMPOSE_PROJECT_NAME:-ch17138}"
docker compose -p "${PROJECT}" up -d --wait db >/dev/null
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
WORK=/tmp/ckpt_m3
rm -rf "${WORK}" && mkdir -p "${WORK}"
cp -r /workspace/environment "${WORK}/environment"
cd "${WORK}"
patch -p1 --forward < /checkpoints/m3/m3.patch >/dev/null
export HARBOR_ENV_DIR="${WORK}/environment"
export PYTHONPATH="${WORK}/environment"
pytest -q -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py -k "test_m1_ or test_m2_ or test_m3_"
python3 - <<PY
from app.db import get_session
from app.audit_vault import verify_audit_chain
with get_session() as s:
    try:
        verify_audit_chain(s)
        raise SystemExit("M3 checkpoint unexpectedly implemented Wave 4 audit verification")
    except NotImplementedError:
        print("M3 boundary OK: Wave 4 not yet implemented at M3")
PY
'
