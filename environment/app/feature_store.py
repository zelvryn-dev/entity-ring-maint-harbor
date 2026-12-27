# SPDX-License-Identifier: MIT
"""Wave 3 America/New_York DST-safe sliding velocity feature store (baseline M1 placeholder)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session


def parse_ny_local_to_utc(local_iso_naive: str, fold: int = 0) -> datetime:
    """Convert naive America/New_York timestamp with explicit fold to UTC (Wave 3)."""
    raise NotImplementedError("Wave 3 NY DST local-to-UTC disambiguation not yet implemented")


def compute_dst_velocity(
    session: Session,
    subject_id: str,
    as_of_utc: datetime | None = None,
) -> dict[str, Any]:
    """Compute DST-safe 1h and 24h sliding velocity windows under VirtualClock (Wave 3)."""
    raise NotImplementedError("Wave 3 DST-safe sliding velocity windows not yet implemented")
