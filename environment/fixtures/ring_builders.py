# SPDX-License-Identifier: MIT
"""Synthetic entity-ring, DST event, and shadow-rule builders (seed=481718)."""
from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from app.decision_api import compute_v1_decision

BASE_EPOCH = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)
EDGE_TYPES = ("device_id", "token_hash", "ip_prefix_24")
TIERS = ("low", "low", "medium", "high")


def subj_token(subject_id: str) -> str:
    digest = hashlib.sha256(f"entity-ring-salt:{subject_id}".encode("utf-8")).hexdigest()[:24]
    return f"tok_{digest}"


def build_ring_entities(
    rng: random.Random,
    ring_count: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[str]]]:
    subjects: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    ring_members_map: dict[str, list[str]] = {}

    for r_idx in range(ring_count):
        ring_id = f"RING-{r_idx:03d}"
        size = 4 if r_idx % 2 == 0 else 3
        members = [f"SUBJ-R{r_idx:03d}-{m}" for m in range(size)]
        ring_members_map[ring_id] = members
        for m_idx, sid in enumerate(members):
            tier = "low" if (r_idx == 0 and m_idx == 0) else rng.choice(TIERS)
            pii = {
                "full_name": f"Synthetic Member {r_idx:03d}-{m_idx}",
                "email": f"syn_{r_idx:03d}_{m_idx}@example.invalid",
                "phone": f"000-0100-{r_idx:03d}{m_idx}",
                "doc_ref": f"SYN-DOC-{r_idx:03d}-{m_idx}",
            }
            subjects.append({
                "subject_id": sid,
                "subject_token_id": subj_token(sid),
                "risk_tier": tier,
                "pii_plaintext_legacy": json.dumps(pii, sort_keys=True),
                "erased": False,
                "created_at_utc": BASE_EPOCH + timedelta(minutes=r_idx),
            })
        for m_idx in range(size):
            src = members[m_idx]
            dst = members[(m_idx + 1) % size]
            et = EDGE_TYPES[(r_idx + m_idx) % 3]
            edges.append({
                "src_subject_id": src,
                "dst_subject_id": dst,
                "edge_type": et,
                "shared_key": f"{et}:{ring_id}:{m_idx}",
                "weight": Decimal("1.50"),
                "created_at_utc": BASE_EPOCH + timedelta(hours=1, minutes=r_idx),
            })
    return subjects, edges, ring_members_map


def build_standalone_subjects() -> list[dict[str, Any]]:
    standalone = [f"SUBJ-CLEAN-{i:03d}" for i in range(178)] + [
        "SUBJ-DST-SPRING",
        "SUBJ-DST-FALL",
    ]
    rows: list[dict[str, Any]] = []
    for idx, sid in enumerate(standalone):
        pii = {
            "full_name": f"Synthetic Solo {idx:03d}",
            "email": f"solo_{idx:03d}@example.invalid",
            "phone": f"000-0200-{idx:04d}",
            "doc_ref": f"SYN-SOLO-{idx:04d}",
        }
        rows.append({
            "subject_id": sid,
            "subject_token_id": subj_token(sid),
            "risk_tier": "low",
            "pii_plaintext_legacy": json.dumps(pii, sort_keys=True),
            "erased": False,
            "created_at_utc": BASE_EPOCH + timedelta(minutes=idx),
        })
    return rows


def build_dst_events(subj_tier: dict[str, str]) -> list[dict[str, Any]]:
    utc = timezone.utc
    dst_specs = [
        ("EVT-DST-SP-1", "SUBJ-DST-SPRING", datetime(2026, 3, 7, 15, 0, tzinfo=utc), 12000),
        ("EVT-DST-SP-2", "SUBJ-DST-SPRING", datetime(2026, 3, 8, 5, 30, tzinfo=utc), 15000),
        ("EVT-DST-SP-3", "SUBJ-DST-SPRING", datetime(2026, 3, 8, 6, 40, tzinfo=utc), 18000),
        ("EVT-DST-SP-4", "SUBJ-DST-SPRING", datetime(2026, 3, 8, 7, 20, tzinfo=utc), 21000),
        ("EVT-DST-SP-5", "SUBJ-DST-SPRING", datetime(2026, 3, 8, 8, 10, tzinfo=utc), 24000),
        ("EVT-DST-FB-1", "SUBJ-DST-FALL", datetime(2026, 10, 31, 16, 0, tzinfo=utc), 11000),
        ("EVT-DST-FB-2", "SUBJ-DST-FALL", datetime(2026, 11, 1, 4, 30, tzinfo=utc), 14000),
        ("EVT-DST-FB-3", "SUBJ-DST-FALL", datetime(2026, 11, 1, 5, 25, tzinfo=utc), 17000),
        ("EVT-DST-FB-4", "SUBJ-DST-FALL", datetime(2026, 11, 1, 6, 20, tzinfo=utc), 19000),
        ("EVT-DST-FB-5", "SUBJ-DST-FALL", datetime(2026, 11, 1, 7, 10, tzinfo=utc), 22000),
    ]
    out: list[dict[str, Any]] = []
    for eid, sid, ts, amt in dst_specs:
        sc, vd = compute_v1_decision(amt, subj_tier[sid])
        out.append({
            "event_id": eid,
            "subject_id": sid,
            "subject_token_id": subj_token(sid),
            "device_id": f"dev-{sid.lower()}",
            "token_hash": f"th_{hashlib.sha256(sid.encode()).hexdigest()[:16]}",
            "ip_prefix_24": "198.51.100.0/24",
            "amount_minor": amt,
            "currency": "USD",
            "ring_id": None,
            "occurred_at_utc": ts,
            "live_score": sc,
            "live_verdict": vd,
        })
    return out


def build_default_shadow_rules() -> list[dict[str, Any]]:
    return [
        {
            "rule_id": "SR-RING-HIGH",
            "name": "High-Risk Multi-Hop Ring Candidate",
            "min_ring_score": Decimal("60.00"),
            "min_vel_1h": 1,
            "min_vel_24h": 1,
            "min_amount_minor": 10000,
            "candidate_verdict": "decline",
            "enabled": True,
            "created_at_utc": BASE_EPOCH,
        },
        {
            "rule_id": "SR-VEL-BURST",
            "name": "Velocity Burst Review Candidate",
            "min_ring_score": Decimal("0.00"),
            "min_vel_1h": 3,
            "min_vel_24h": 3,
            "min_amount_minor": 5000,
            "candidate_verdict": "review",
            "enabled": True,
            "created_at_utc": BASE_EPOCH,
        },
        {
            "rule_id": "SR-DISABLED-TEST",
            "name": "Disabled Control Shadow Rule",
            "min_ring_score": Decimal("0.00"),
            "min_vel_1h": 0,
            "min_vel_24h": 0,
            "min_amount_minor": 0,
            "candidate_verdict": "decline",
            "enabled": False,
            "created_at_utc": BASE_EPOCH,
        },
    ]
