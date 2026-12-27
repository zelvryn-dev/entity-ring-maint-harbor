#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify 4 anti-fraud negative controls are caught (exit non-zero) by test_outputs.py."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

CONTROLS = (
    (
        "nc1_shadow_mutates_live_verdict",
        "app/decision_api.py",
        '        shadow_count = len(logs)\n    except NotImplementedError:',
        '        shadow_count = len(logs)\n'
        '        if logs and any(x["drift_flag"] for x in logs):\n'
        '            live_verdict = logs[0]["shadow_verdict"]\n'
        '    except NotImplementedError:',
        "test_m3_shadow",
    ),
    (
        "nc2_broken_cycle_detection",
        "app/graph_engine.py",
        "cycle_detected = _has_undirected_cycle(members, list(unique_pairs))",
        "cycle_detected = False",
        "test_m2_",
    ),
    (
        "nc3_naive_dst_wallclock_hour",
        "app/feature_store.py",
        "    win_1h_start = ref_utc - timedelta(seconds=3600)",
        "    naive_ny = ref_ny.replace(tzinfo=None) - timedelta(hours=1)\n"
        "    win_1h_start = naive_ny.replace(tzinfo=NY_TZ).astimezone(timezone.utc)",
        "test_m3_dst_spring",
    ),
    (
        "nc4_erasure_deletes_edges",
        "app/audit_vault.py",
        "    subj.erased = True\n    subj.erased_at_utc = now",
        "    from sqlalchemy import delete\n"
        "    from app.models import EntityEdge\n"
        "    cond = (\n"
        "        (EntityEdge.src_subject_id == subject_id)\n"
        "        | (EntityEdge.dst_subject_id == subject_id)\n"
        "    )\n"
        "    session.execute(delete(EntityEdge).where(cond))\n"
        "    subj.erased = True\n    subj.erased_at_utc = now",
        "test_m4_dek",
    ),
)


def main() -> int:
    base = Path("/tmp/nc_oracle_base")
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    shutil.copytree("/workspace/environment", base / "environment")
    subprocess.run(
        ["bash", "/solution/solve.sh"],
        env={**os.environ, "HARBOR_WORKSPACE": str(base)},
        check=True,
        capture_output=True,
    )

    caught = 0
    for name, rel_path, target, replacement, k_expr in CONTROLS:
        work = Path(f"/tmp/nc_run_{name}")
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(base / "environment", work)
        f = work / rel_path
        src = f.read_text(encoding="utf-8")
        if target not in src:
            raise RuntimeError(f"Negative control {name} snippet not found in {rel_path}")
        f.write_text(src.replace(target, replacement, 1), encoding="utf-8")

        proc = subprocess.run(
            [
                "pytest", "-q", "-x", "-o", "cache_dir=/tmp/pytest_cache",
                "/tests/test_outputs.py", "-k", k_expr,
            ],
            env={**os.environ, "HARBOR_ENV_DIR": str(work), "PYTHONPATH": str(work)},
            capture_output=True,
            text=True,
            check=False,
        )
        shutil.rmtree(work, ignore_errors=True)
        if proc.returncode == 0:
            print(f"FAIL: Negative control {name} unexpectedly passed!")
            return 1
        caught += 1
        print(f"CAUGHT: {name} (pytest exit={proc.returncode})")

    print(f"All {caught}/{len(CONTROLS)} negative controls caught cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
