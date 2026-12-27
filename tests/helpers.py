# SPDX-License-Identifier: MIT
"""Reusable request payload builders for behavior-only verification tests."""
from __future__ import annotations

from typing import Any


def decide_payload(
    event_id: str,
    subject_id: str,
    amount_minor: int,
    occurred_at_utc: str = "2026-03-08T08:00:00Z",
    *,
    device_id: str | None = None,
    token_hash: str | None = None,
    ip_prefix_24: str = "198.51.100.0/24",
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "subject_id": subject_id,
        "device_id": device_id or f"dev-{subject_id.lower()}",
        "token_hash": token_hash or f"th_{event_id.lower()}",
        "ip_prefix_24": ip_prefix_24,
        "amount_minor": amount_minor,
        "currency": "USD",
        "occurred_at_utc": occurred_at_utc,
    }


def sample_pii(tag: str = "000-0") -> dict[str, str]:
    slug = tag.replace("-", "_")
    return {
        "full_name": f"Synthetic Member {tag}",
        "email": f"syn_{slug}@example.invalid",
        "phone": f"000-0100-{slug[:4]}",
        "doc_ref": f"SYN-DOC-{tag}",
    }
