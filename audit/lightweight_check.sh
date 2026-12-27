#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Docker-free lightweight integrity and structure verification for entity_ring_maint_harbor.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

echo "[1/4] Checking required Harbor repository files..."
REQUIRED=(
  "Dockerfile"
  "docker-compose.yml"
  "instruction.md"
  "task.yaml"
  "pyproject.toml"
  "requirements.lock"
  "LICENSE"
  "LICENSE_AND_PROVENANCE.md"
  "solution/solve.sh"
  "solution/reference.patch"
  "solution/alt_impl_bfs.patch"
  "tests/test_outputs.py"
  "tests/test_anti_cheat.py"
  "milestones/DAG.json"
  "milestones/trace.jsonl"
  "checkpoints/m1/verify.sh"
  "checkpoints/m2/verify.sh"
  "checkpoints/m3/verify.sh"
  "checkpoints/m4/verify.sh"
  "audit/verify_all.sh"
  "audit/run_mutants.py"
  "audit/run_negative_controls.py"
  "audit/run_alt_impl.py"
)
for f in "${REQUIRED[@]}"; do
  if [[ ! -f "${f}" ]]; then
    echo "MISSING required file: ${f}" >&2
    exit 1
  fi
done
echo "Required files OK (${#REQUIRED[@]} checked)."

echo "[2/4] Verifying SHA256SUMS manifest (if generated)..."
if [[ -f "audit/SHA256SUMS" ]]; then
  sha256sum -c audit/SHA256SUMS >/dev/null
  echo "SHA256SUMS OK."
else
  echo "SKIP: audit/SHA256SUMS not generated yet."
fi

echo "[3/4] Dry-applying reference, alt-impl BFS, and checkpoint patches + py_compile..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
for p in solution/reference.patch solution/alt_impl_bfs.patch checkpoints/m2/m2.patch checkpoints/m3/m3.patch checkpoints/m4/m4.patch; do
  SUB="${TMP_DIR}/$(basename "${p}" .patch)"
  mkdir -p "${SUB}"
  cp -r environment "${SUB}/environment"
  (cd "${SUB}" && patch -p1 --forward < "${REPO_ROOT}/${p}" >/dev/null)
  python3 -m py_compile "${SUB}"/environment/app/*.py "${SUB}"/environment/fixtures/*.py
done
python3 -m py_compile tests/*.py audit/*.py
echo "Patches + Python compilation OK."

echo "[4/4] Validating DAG.json acyclicity, trace.jsonl schema, and audit report summaries..."
python3 - <<'PY'
import json
from pathlib import Path

dag = json.loads(Path("milestones/DAG.json").read_text(encoding="utf-8"))
ids = {m["id"] for m in dag["milestones"]}
assert ids == {"m1", "m2", "m3", "m4"}, f"Unexpected milestone ids: {ids}"
indeg = {m["id"]: len(m["depends_on"]) for m in dag["milestones"]}
adj = {m["id"]: [] for m in dag["milestones"]}
for m in dag["milestones"]:
    for dep in m["depends_on"]:
        assert dep in ids
        adj[dep].append(m["id"])
q = [k for k, v in indeg.items() if v == 0]
order = []
while q:
    cur = q.pop(0)
    order.append(cur)
    for nxt in adj[cur]:
        indeg[nxt] -= 1
        if indeg[nxt] == 0:
            q.append(nxt)
assert len(order) == len(ids), "DAG contains cycle"

req_fields = {"timestamp", "wait_ms", "input_tokens", "output_tokens", "milestone_id"}
seen = set()
for line in Path("milestones/trace.jsonl").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    rec = json.loads(line)
    assert req_fields.issubset(rec.keys()), f"Missing trace fields in {rec}"
    assert rec["milestone_id"] in ids
    seen.add(rec["milestone_id"])
assert seen == ids, f"Untraced milestones: {ids - seen}"

if Path("audit/mutation_report.json").exists():
    mr = json.loads(Path("audit/mutation_report.json").read_text(encoding="utf-8"))["summary"]
    assert mr["passed_threshold"] is True, f"Mutation audit did not pass: {mr}"
if Path("audit/repro_report.json").exists():
    rr = json.loads(Path("audit/repro_report.json").read_text(encoding="utf-8"))
    assert rr["within_build_match"] and rr["cross_build_match"], f"Repro check failed: {rr}"
print(f"DAG order={order}, traced={sorted(seen)} -> LIGHTWEIGHT CHECK PASS")
PY
