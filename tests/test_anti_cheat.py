# SPDX-License-Identifier: MIT
"""Anti-cheat, isolation, clock monotonicity, and dynamic anti-hardcoding checks."""
from __future__ import annotations

import secrets
import socket
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.audit_vault import (
    decrypt_subject_pii,
    encrypt_subject_pii,
    shred_subject_dek,
    verify_audit_chain,
)
from app.clock import DEFAULT_CLOCK_ISO, get_clock
from app.db import get_session
from app.decision_api import DecideRequest, process_decision
from app.feature_store import compute_dst_velocity
from app.graph_engine import score_entity_ring
from app.models import AuditChainEntry, EntityEdge, ShadowDriftLog, Subject
from fixtures.seed_synthetic import SEED, reset_and_seed


def test_network_egress_blocked() -> None:
    """Internal Docker network must block external internet sockets."""
    with pytest.raises(OSError):
        sock = socket.create_connection(("1.1.1.1", 443), timeout=1.5)
        sock.close()


def test_virtual_clock_controls_velocity_and_rejects_rewind() -> None:
    reset_and_seed(SEED)
    get_clock().set_utc(datetime(2026, 3, 8, 7, 30, tzinfo=timezone.utc), allow_reset=True)
    with pytest.raises(ValueError):
        get_clock().set_utc(datetime(2026, 3, 8, 7, 0, tzinfo=timezone.utc))
    with get_session() as session:
        vel = compute_dst_velocity(session, "SUBJ-DST-SPRING")
    assert vel["as_of_utc"].startswith("2026-03-08T07:30:00")
    assert vel["vel_1h_count"] == 2
    get_clock().set_iso(DEFAULT_CLOCK_ISO, allow_reset=True)


def test_dynamic_runtime_nonce_anti_hardcoding() -> None:
    """Dynamically generated subjects, edges, rules, and PII must score accurately at runtime."""
    reset_and_seed(SEED)
    nonce = secrets.token_hex(4)
    s0, s1, s2 = f"SUBJ-DYN-{nonce}-0", f"SUBJ-DYN-{nonce}-1", f"SUBJ-DYN-{nonce}-2"
    ts = datetime(2026, 3, 8, 12, 0, tzinfo=timezone.utc)
    get_clock().set_utc(ts, allow_reset=True)

    with get_session() as session:
        for sid in (s0, s1, s2):
            session.add(
                Subject(
                    subject_id=sid,
                    subject_token_id=f"tok_dyn_{nonce}_{sid[-1]}",
                    risk_tier="low",
                    erased=False,
                    created_at_utc=ts,
                )
            )
        session.add_all([
            EntityEdge(
                src_subject_id=s0, dst_subject_id=s1, edge_type="device_id",
                shared_key=f"dev:{nonce}", weight=Decimal("1.00"), created_at_utc=ts,
            ),
            EntityEdge(
                src_subject_id=s1, dst_subject_id=s2, edge_type="token_hash",
                shared_key=f"tok:{nonce}", weight=Decimal("1.00"), created_at_utc=ts,
            ),
            EntityEdge(
                src_subject_id=s2, dst_subject_id=s0, edge_type="ip_prefix_24",
                shared_key=f"ip:{nonce}", weight=Decimal("1.00"), created_at_utc=ts,
            ),
        ])
        session.flush()

        ring = score_entity_ring(session, s0, max_depth=4)
        assert ring["ring_members"] == sorted([s0, s1, s2])
        assert ring["cycle_detected"] is True
        assert ring["ring_score"] == Decimal("74.00")

        dyn_pii = {
            "full_name": f"Dyn {nonce}",
            "email": f"dyn_{nonce}@example.invalid",
            "doc_ref": f"SYN-DOC-{nonce}",
        }
        encrypt_subject_pii(session, s0, dyn_pii)
        assert decrypt_subject_pii(session, s0) == dyn_pii

        dec = process_decision(
            session,
            DecideRequest(
                event_id=f"EVT-DYN-{nonce}",
                subject_id=s0,
                device_id=f"dev-{nonce}",
                token_hash=f"th_{nonce}",
                ip_prefix_24="198.51.100.0/24",
                amount_minor=15000,
                currency="USD",
                occurred_at_utc="2026-03-08T12:00:00Z",
            ),
        )
        assert dec["live_verdict"] == "approve"
        assert dec["live_score"] == "18.00"

        shred_subject_dek(session, s0, reason=f"dyn_erasure_{nonce}")
        with pytest.raises(PermissionError):
            decrypt_subject_pii(session, s0)

        chain = verify_audit_chain(session)
        assert chain["valid"] is True

        for row in session.execute(select(AuditChainEntry)).scalars().all():
            assert "@example.invalid" not in row.payload_json
            assert f"SYN-DOC-{nonce}" not in row.payload_json
        drift_rows = session.execute(
            select(ShadowDriftLog).where(ShadowDriftLog.event_id == f"EVT-DYN-{nonce}")
        ).scalars().all()
        assert len(drift_rows) == 2
    get_clock().set_iso(DEFAULT_CLOCK_ISO, allow_reset=True)
