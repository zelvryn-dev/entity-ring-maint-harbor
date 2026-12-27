# SPDX-License-Identifier: MIT
"""Wave 1 entity-graph ring scoring module (baseline M1 placeholder)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

VALID_EDGE_TYPES = ("device_id", "token_hash", "ip_prefix_24")


def score_entity_ring(session: Session, subject_id: str, max_depth: int = 4) -> dict[str, Any]:
    """Compute cycle-safe multi-hop ring score for subject_id (to be implemented in Wave 1)."""
    raise NotImplementedError("Wave 1 cycle-safe entity ring scoring not yet implemented")
