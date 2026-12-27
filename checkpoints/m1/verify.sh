#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Checkpoint M1 verifier: validates seed=481718, frozen V1 parity, and M2 stub boundary.
set -euo pipefail

PROJECT="${COMPOSE_PROJECT_NAME:-ch17138}"
docker compose -p "${PROJECT}" up -d --wait db >/dev/null
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
pytest -q -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py -k "test_m1_"
python3 - <<PY
from app.db import get_session
from app.graph_engine import score_entity_ring
with get_session() as s:
    try:
        score_entity_ring(s, "SUBJ-R000-0")
        raise SystemExit("M1 baseline unexpectedly implemented Wave 1 ring scoring")
    except NotImplementedError:
        print("M1 boundary OK: Wave 1 not yet implemented in baseline")
PY
'
