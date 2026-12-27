#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify alternative iterative BFS implementation passes 100% of test_outputs.py + ruff."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def main() -> int:
    work = Path("/tmp/alt_impl_eval")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    shutil.copytree("/workspace/environment", work / "environment")
    shutil.copy2("/workspace/pyproject.toml", work / "pyproject.toml")

    with open("/solution/alt_impl_bfs.patch", "rb") as fh:
        subprocess.run(["patch", "-p1", "--forward"], cwd=str(work), stdin=fh, check=True)

    subprocess.run(
        ["ruff", "check", "--config", str(work / "pyproject.toml"), str(work / "environment")],
        check=True,
    )
    proc = subprocess.run(
        ["pytest", "-v", "-o", "cache_dir=/tmp/pytest_cache", "/tests/test_outputs.py"],
        env={
            **os.environ,
            "HARBOR_ENV_DIR": str(work / "environment"),
            "PYTHONPATH": str(work / "environment"),
        },
        check=False,
    )
    shutil.rmtree(work, ignore_errors=True)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
