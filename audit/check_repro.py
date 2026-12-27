#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify deterministic seed=481718 reproducibility across repeated runs and Docker builds."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ENV_DIR = Path("/workspace/environment")
if str(ENV_DIR) not in sys.path:
    sys.path.insert(0, str(ENV_DIR))

from fixtures.seed_synthetic import SEED, reset_and_seed  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare-hash", default=None)
    args = parser.parse_args()

    r1 = reset_and_seed(SEED)
    r2 = reset_and_seed(SEED)
    same_runs = r1["fingerprint_sha256"] == r2["fingerprint_sha256"]
    cross_build_match = (
        True if args.compare_hash is None else (r1["fingerprint_sha256"] == args.compare_hash)
    )
    report = {
        "seed": SEED,
        "subjects": r1["subjects"],
        "rings": r1["rings"],
        "edges": r1["edges"],
        "events": r1["events"],
        "shadow_rules": r1["shadow_rules"],
        "run1_sha256": r1["fingerprint_sha256"],
        "run2_sha256": r2["fingerprint_sha256"],
        "within_build_match": same_runs,
        "compare_hash": args.compare_hash,
        "cross_build_match": cross_build_match,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if (same_runs and cross_build_match) else 1


if __name__ == "__main__":
    raise SystemExit(main())
