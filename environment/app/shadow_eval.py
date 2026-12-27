# SPDX-License-Identifier: MIT
"""Wave 2 isolated shadow-rule rollout and A/B drift diffing (baseline M1 placeholder)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session


def evaluate_shadow_rules(
    session: Session,
    *,
    event_id: str,
    subject_id: str,
    subject_token_id: str,
    amount_minor: int,
    live_score: Decimal,
    live_verdict: str,
    ring_score: Decimal,
    vel_1h_count: int,
    vel_24h_count: int,
    evaluated_at_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Evaluate enabled shadow rules without mutating live verdicts (Wave 2)."""
    raise NotImplementedError("Wave 2 isolated shadow-rule rollout not yet implemented")
