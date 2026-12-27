# SPDX-License-Identifier: MIT
"""Shared pytest fixtures for entity_ring_maint_harbor verification."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

ENV_DIR = Path(
    __import__("os").environ.get("HARBOR_ENV_DIR", "/workspace/environment")
).resolve()
if str(ENV_DIR) not in sys.path:
    sys.path.insert(0, str(ENV_DIR))

from app.clock import DEFAULT_CLOCK_ISO, get_clock  # noqa: E402
from app.decision_api import app  # noqa: E402
from fixtures.seed_synthetic import SEED, reset_and_seed  # noqa: E402


@pytest.fixture()
def seeded_db() -> Iterator[dict]:
    """Reset Postgres schema, run Alembic upgrade head, seed seed=481718, reset VirtualClock."""
    get_clock().set_iso(DEFAULT_CLOCK_ISO, allow_reset=True)
    summary = reset_and_seed(SEED)
    yield summary
    get_clock().set_iso(DEFAULT_CLOCK_ISO, allow_reset=True)


@pytest.fixture()
def api_client(seeded_db: dict) -> Iterator[TestClient]:
    """FastAPI TestClient bound to freshly seeded Postgres state."""
    with TestClient(app) as client:
        yield client
