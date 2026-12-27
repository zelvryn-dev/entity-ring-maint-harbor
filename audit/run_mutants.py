#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fast semantic mutation testing harness (24 domain mutants, target <3 min, >=90% kill)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from mutant_catalog import MUTANTS  # noqa: E402


def prepare_oracle_tree(base_work: Path) -> Path:
    if base_work.exists():
        shutil.rmtree(base_work)
    base_work.mkdir(parents=True)
    shutil.copytree("/workspace/environment", base_work / "environment")
    proc = subprocess.run(
        ["bash", "/solution/solve.sh"],
        env={**os.environ, "HARBOR_WORKSPACE": str(base_work)},
        capture_output=True,
        text=True,
        check=True,
    )
    _ = proc.stdout
    return base_work / "environment"


def main() -> int:
    t0 = time.monotonic()
    base_work = Path("/tmp/mutant_oracle_base")
    oracle_env = prepare_oracle_tree(base_work)

    results = []
    killed = 0
    for spec in MUTANTS:
        m_start = time.monotonic()
        m_env = Path(f"/tmp/mutant_run_{spec.mutant_id}")
        if m_env.exists():
            shutil.rmtree(m_env)
        shutil.copytree(oracle_env, m_env)

        target_file = m_env / spec.rel_path
        src = target_file.read_text(encoding="utf-8")
        if spec.target not in src:
            msg = f"Mutant {spec.mutant_id} target snippet not found in {spec.rel_path}"
            raise RuntimeError(msg)
        target_file.write_text(src.replace(spec.target, spec.replacement, 1), encoding="utf-8")

        env = {
            **os.environ,
            "HARBOR_ENV_DIR": str(m_env),
            "PYTHONPATH": str(m_env),
        }
        proc = subprocess.run(
            [
                "pytest", "-q", "-x", "-o", "cache_dir=/tmp/pytest_cache",
                "/tests/test_outputs.py", "-k", spec.test_expr,
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        is_killed = proc.returncode != 0
        if is_killed:
            killed += 1
        results.append({
            "mutant_id": spec.mutant_id,
            "wave": spec.wave,
            "file": spec.rel_path,
            "description": spec.description,
            "killed": is_killed,
            "pytest_rc": proc.returncode,
            "elapsed_seconds": round(time.monotonic() - m_start, 3),
        })
        shutil.rmtree(m_env, ignore_errors=True)

    elapsed = round(time.monotonic() - t0, 3)
    total = len(MUTANTS)
    kill_rate = round(killed / total, 4) if total else 0.0
    report = {
        "summary": {
            "total_mutants": total,
            "killed": killed,
            "survived": total - killed,
            "kill_rate": kill_rate,
            "elapsed_seconds": elapsed,
            "target_kill_rate": 0.90,
            "passed_threshold": kill_rate >= 0.90 and elapsed < 180.0,
        },
        "mutants": results,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["summary"]["passed_threshold"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
