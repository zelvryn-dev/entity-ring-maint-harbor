#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# One-command offline verifier for AC1-AC6 (entity_ring_maint_harbor).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HARBOR_KIT="${HARBOR_KIT_DIR:-/opt/clawhunt-build/harbor_kit}"
PROJECT="${COMPOSE_PROJECT_NAME:-ch17138}"

cd "${REPO_ROOT}"
mkdir -p audit

echo "=== [AC1] 2x Clean Docker Compose Builds + Seed=481718 Reproducibility ==="
docker compose -p "${PROJECT}" build --no-cache grader
docker compose -p "${PROJECT}" up -d --wait db
HASH1="$(docker compose -p "${PROJECT}" run --rm -T grader python3 /audit/check_repro.py | tee /tmp/ch17138_repro1.json | python3 -c 'import json,sys; print(json.load(sys.stdin)["run1_sha256"])')"
echo "Build 1 seed SHA-256: ${HASH1}"

docker compose -p "${PROJECT}" build --no-cache grader
docker compose -p "${PROJECT}" up -d --wait db
docker compose -p "${PROJECT}" run --rm -T grader python3 /audit/check_repro.py --compare-hash "${HASH1}" | tee audit/repro_report.json

echo "=== [AC2a] NOP Baseline Verification (must fail test_outputs.py) ==="
set +e
docker compose -p "${PROJECT}" run --rm -T grader pytest -q -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py > audit/nop_result.txt 2>&1
NOP_RC=$?
set -e
echo "NOP exit code: ${NOP_RC}"
if [[ "${NOP_RC}" -eq 0 ]]; then
  echo "ERROR: NOP baseline unexpectedly passed test_outputs.py" >&2
  exit 1
fi

echo "=== [AC2b] Oracle Reference Solution Verification (must pass test_outputs.py + ruff) ==="
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
WORK=/tmp/oracle_eval
rm -rf "${WORK}" && mkdir -p "${WORK}"
cp -r /workspace/environment "${WORK}/environment"
cp /workspace/pyproject.toml "${WORK}/pyproject.toml"
ruff check --config "${WORK}/pyproject.toml" /workspace/environment /tests /audit
HARBOR_WORKSPACE="${WORK}" bash /solution/solve.sh
ruff check --config "${WORK}/pyproject.toml" "${WORK}/environment"
export HARBOR_ENV_DIR="${WORK}/environment"
export PYTHONPATH="${WORK}/environment"
pytest -v -o cache_dir=/tmp/pytest_cache /tests/test_outputs.py
' > audit/oracle_result.txt 2>&1
echo "Oracle verification: PASS"

echo "=== [AC2c] Negative Controls (4/4 domain failure modes caught) ==="
docker compose -p "${PROJECT}" run --rm -T grader python3 /audit/run_negative_controls.py > audit/negative_controls.txt 2>&1
echo "Negative controls: PASS (4/4 caught)"

echo "=== [AC2d] Alternative BFS Implementation Verification (behavior-only non-overfitting) ==="
docker compose -p "${PROJECT}" run --rm -T grader python3 /audit/run_alt_impl.py > audit/alt_impl_result.txt 2>&1
echo "Alternative BFS implementation: PASS"

echo "=== [AC3] Domain Mutation Audit (24 mutants, <3 min, >=90% kill rate) ==="
docker compose -p "${PROJECT}" run --rm -T grader python3 /audit/run_mutants.py > audit/mutation_report.json
python3 -c 'import json; s=json.load(open("audit/mutation_report.json"))["summary"]; print("Mutants: %d/%d caught (%.1f%%) in %.2fs" % (s["killed"], s["total_mutants"], s["kill_rate"]*100, s["elapsed_seconds"]))'

echo "=== [AC4] Milestone DAG, Checkpoints Replay (M1->M4) & trace.jsonl ==="
COMPOSE_PROJECT_NAME="${PROJECT}" python3 "${HARBOR_KIT}/verify_milestones.py" "${REPO_ROOT}"   --replay   --require-replay-scripts   --require-all-milestones-traced   --report-out "${REPO_ROOT}/audit/milestones_report.json" >/dev/null
echo "Milestones replay verification: PASS"

echo "=== [AC5] Anti-Cheat Isolation & Solve Container /tests Unmounted Probe ==="
docker compose -p "${PROJECT}" run --rm -T solve bash -c '
if [[ -e /tests || -e /solution || -e /checkpoints ]]; then
  echo "ERROR: hidden evaluation paths visible inside solve container" >&2
  exit 1
fi
echo "Solve container isolation OK: /tests, /solution, /checkpoints absent"
'
docker compose -p "${PROJECT}" run --rm -T grader bash -c '
set -euo pipefail
WORK=/tmp/anticheat_eval
rm -rf "${WORK}" && mkdir -p "${WORK}"
cp -r /workspace/environment "${WORK}/environment"
HARBOR_WORKSPACE="${WORK}" bash /solution/solve.sh >/dev/null
export HARBOR_ENV_DIR="${WORK}/environment"
export PYTHONPATH="${WORK}/environment"
pytest -v -o cache_dir=/tmp/pytest_cache /tests/test_anti_cheat.py
'
echo "Anti-cheat pytest: PASS"

echo "=== [AC6] Compliance Scan (SPDX/Secret/PII) & Deterministic SHA256SUMS ==="
python3 "${HARBOR_KIT}/check_licenses.py" "${REPO_ROOT}"   --strict-unknown   --spdx-out "${REPO_ROOT}/audit/spdx_inventory.json"   --report-out "${REPO_ROOT}/audit/compliance_scan.txt" >/dev/null
echo "Compliance scan: PASS"

python3 "${HARBOR_KIT}/sha256_manifest.py" generate "${REPO_ROOT}" --manifest audit/SHA256SUMS >/dev/null
python3 "${HARBOR_KIT}/sha256_manifest.py" verify "${REPO_ROOT}" --manifest audit/SHA256SUMS >/dev/null
echo "SHA256SUMS manifest: PASS"

bash audit/lightweight_check.sh
echo "ALL AC1-AC6 CHECKS PASSED for entity_ring_maint_harbor"
