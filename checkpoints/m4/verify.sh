#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Checkpoint M4 verifier: applies m4.patch and verifies full M1-M4 coupled suite.
set -euo pipefail

PROJECT="${COMPOSE_PROJECT_NAME:-ch17138}"
docker compose -p "${PROJECT}" up -d --wait db >/dev/null
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
WORK=/tmp/ckpt_m4
rm -rf "${WORK}" && mkdir -p "${WORK}"
cp -r /workspace/environment "${WORK}/environment"
cd "${WORK}"
patch -p1 --forward < /checkpoints/m4/m4.patch >/dev/null
export HARBOR_ENV_DIR="${WORK}/environment"
export PYTHONPATH="${WORK}/environment"
pytest -q -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py
'
