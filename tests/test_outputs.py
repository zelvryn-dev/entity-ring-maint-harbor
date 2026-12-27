# SPDX-License-Identifier: MIT
"""Behavior-only verification suite covering M1 baseline and Waves 1-4."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text

from app.audit_vault import (
    append_audit_entry,
    decrypt_subject_pii,
    encrypt_subject_pii,
    shred_subject_dek,
    verify_audit_chain,
)
from app.clock import get_clock
from app.db import get_session
from app.feature_store import parse_ny_local_to_utc
from app.graph_engine import score_entity_ring
from app.models import (
    AuditChainEntry,
    EntityEdge,
    RiskEvent,
    ShadowDriftLog,
    Subject,
    SubjectDek,
)
from fixtures.seed_synthetic import SEED, reset_and_seed
from helpers import decide_payload, sample_pii


def test_m1_seed_reproducibility_and_volume(seeded_db: dict) -> None:
    assert seeded_db["seed"] == SEED
    assert seeded_db["rings"] == 180
    assert seeded_db["subjects"] == 810
    assert seeded_db["edges"] == 630
    assert seeded_db["events"] == 4000
    assert seeded_db["shadow_rules"] == 3
    assert reset_and_seed(SEED)["fingerprint_sha256"] == seeded_db["fingerprint_sha256"]


def test_m1_v1_decide_contract_and_parity(api_client) -> None:
    r1 = api_client.post("/v1/decide", json=decide_payload("EVT-M1-P1", "SUBJ-CLEAN-000", 15000))
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["decision_version"] == "v1"
    assert b1["live_score"] == "18.00"
    assert b1["live_verdict"] == "approve"
    assert b1["subject_token_id"].startswith("tok_")
    assert len(b1["audit_hash"]) == 64

    r2 = api_client.post(
        "/v1/decide",
        json=decide_payload("EVT-M1-P2", "SUBJ-CLEAN-001", 120000, "2026-03-08T08:05:00Z"),
    )
    assert r2.status_code == 200
    assert r2.json()["live_score"] == "52.00"
    assert r2.json()["live_verdict"] == "review"


def test_m2_ring_scoring_cyclic_and_multihop(api_client) -> None:
    r4 = api_client.get("/v1/rings/SUBJ-R000-0?max_depth=4")
    assert r4.status_code == 200
    d4 = r4.json()
    assert d4["ring_members"] == ["SUBJ-R000-0", "SUBJ-R000-1", "SUBJ-R000-2", "SUBJ-R000-3"]
    assert d4["max_hop"] == 2
    assert d4["edge_count"] == 4
    assert d4["shared_dimensions"] == ["device_id", "ip_prefix_24", "token_hash"]
    assert d4["cycle_detected"] is True
    assert Decimal(d4["ring_score"]) == Decimal("90.50")

    r3 = api_client.get("/v1/rings/SUBJ-R001-0?max_depth=4")
    assert r3.status_code == 200
    d3 = r3.json()
    assert len(d3["ring_members"]) == 3
    assert d3["max_hop"] == 1
    assert d3["cycle_detected"] is True
    assert Decimal(d3["ring_score"]) == Decimal("74.00")


def test_m2_ring_scoring_acyclic_chain_and_depth_bound(seeded_db: dict) -> None:
    now = datetime(2026, 3, 8, 8, 0, tzinfo=timezone.utc)
    nodes = [f"SUBJ-CHAIN-{i}" for i in range(6)]
    with get_session() as session:
        for i in range(5):
            session.add(
                EntityEdge(
                    src_subject_id=nodes[i],
                    dst_subject_id=nodes[i + 1],
                    edge_type="device_id",
                    shared_key=f"chain:{i}",
                    weight=Decimal("1.00"),
                    created_at_utc=now,
                )
            )
        session.flush()

        res_d2 = score_entity_ring(session, nodes[0], max_depth=2)
        assert res_d2["ring_members"] == nodes[:3]
        assert res_d2["max_hop"] == 2
        assert res_d2["cycle_detected"] is False
        assert res_d2["ring_score"] == Decimal("43.00")

        res_d4 = score_entity_ring(session, nodes[0], max_depth=4)
        assert res_d4["ring_members"] == nodes[:5]
        assert res_d4["max_hop"] == 4
        assert res_d4["cycle_detected"] is False
        assert res_d4["ring_score"] == Decimal("71.00")

        solo = score_entity_ring(session, "SUBJ-CLEAN-000", max_depth=4)
        assert solo["ring_members"] == ["SUBJ-CLEAN-000"]
        assert solo["cycle_detected"] is False
        assert solo["ring_score"] == Decimal("0.00")

        with pytest.raises(ValueError):
            score_entity_ring(session, nodes[0], max_depth=0)


def test_m3_shadow_isolation_and_ab_drift_diffing(api_client) -> None:
    resp = api_client.post(
        "/v1/decide",
        json=decide_payload("EVT-SHADOW-ISO-001", "SUBJ-R000-0", 15000),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["live_score"] == "18.00"
    assert body["live_verdict"] == "approve"
    assert body["extensions"]["shadow_evaluated"] == 2

    drift = api_client.get("/v1/shadow/drift?event_id=EVT-SHADOW-ISO-001").json()
    assert drift["count"] == 2
    by_rule = {item["rule_id"]: item for item in drift["items"]}
    assert "SR-DISABLED-TEST" not in by_rule
    assert by_rule["SR-RING-HIGH"]["live_verdict"] == "approve"
    assert by_rule["SR-RING-HIGH"]["shadow_verdict"] == "decline"
    assert by_rule["SR-RING-HIGH"]["drift_flag"] is True
    assert Decimal(by_rule["SR-RING-HIGH"]["score_delta"]) > Decimal("30.00")
    assert by_rule["SR-VEL-BURST"]["shadow_verdict"] == "approve"
    assert by_rule["SR-VEL-BURST"]["drift_flag"] is False

    # Low amount fails SR-RING-HIGH min_amount_minor gate
    api_client.post(
        "/v1/decide",
        json=decide_payload("EVT-SH-LOW", "SUBJ-R000-0", 500, "2026-03-08T08:02:00Z"),
    )
    low_items = api_client.get("/v1/shadow/drift?event_id=EVT-SH-LOW").json()["items"]
    low_map = {x["rule_id"]: x for x in low_items}
    assert low_map["SR-RING-HIGH"]["drift_flag"] is False

    # Clean non-ring subject with 3 earlier 24h events + 1 recent event:
    # vel_24h >= 3 but vel_1h == 1 -> fails both SR-RING-HIGH and SR-VEL-BURST
    for idx, ts in enumerate(("05:00:00Z", "05:10:00Z", "05:20:00Z")):
        api_client.post(
            "/v1/decide",
            json=decide_payload(f"EVT-SH-HIST-{idx}", "SUBJ-CLEAN-010", 6000, f"2026-03-08T{ts}"),
        )
    api_client.post(
        "/v1/decide",
        json=decide_payload("EVT-SH-CLEAN", "SUBJ-CLEAN-010", 20000, "2026-03-08T08:03:00Z"),
    )
    cln_map = {
        x["rule_id"]: x
        for x in api_client.get("/v1/shadow/drift?event_id=EVT-SH-CLEAN").json()["items"]
    }
    assert cln_map["SR-RING-HIGH"]["drift_flag"] is False
    assert cln_map["SR-VEL-BURST"]["drift_flag"] is False

    with get_session() as session:
        ev = session.get(RiskEvent, "EVT-SHADOW-ISO-001")
        assert ev is not None and ev.live_verdict == "approve"


def test_m3_dst_spring_forward_23h_and_1h_window(api_client) -> None:
    get_clock().set_utc(datetime(2026, 3, 8, 7, 30, tzinfo=timezone.utc), allow_reset=True)
    resp = api_client.get("/v1/features/SUBJ-DST-SPRING/velocity")
    assert resp.status_code == 200
    vel = resp.json()
    assert vel["local_day_hours"] == 23
    assert vel["dst_transition"] == "spring_forward"
    assert vel["vel_1h_count"] == 2
    assert vel["vel_1h_amount_minor"] == 39000
    assert vel["vel_24h_count"] == 4
    assert vel["vel_24h_amount_minor"] == 66000
    assert vel["local_day_count"] == 4


def test_m3_dst_fall_back_25h_and_fold_disambiguation(api_client) -> None:
    utc_f0 = parse_ny_local_to_utc("2026-11-01T01:30:00", fold=0)
    utc_f1 = parse_ny_local_to_utc("2026-11-01T01:30:00", fold=1)
    assert utc_f0 == datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc)
    assert utc_f1 == datetime(2026, 11, 1, 6, 30, tzinfo=timezone.utc)
    assert int((utc_f1 - utc_f0).total_seconds()) == 3600

    with pytest.raises(ValueError):
        parse_ny_local_to_utc("2026-11-01T01:30:00", fold=2)

    # At 06:22Z (01:22 EST fold=1), 05:25Z (fold=0) and 06:20Z (fold=1) are within 60m
    v1 = api_client.get(
        "/v1/features/SUBJ-DST-FALL/velocity?as_of_utc=2026-11-01T06:22:00Z"
    ).json()
    assert v1["local_day_hours"] == 25
    assert v1["dst_transition"] == "fall_back"
    assert v1["ny_fold"] == 1
    assert v1["vel_1h_count"] == 2
    assert v1["vel_1h_amount_minor"] == 36000
    assert v1["vel_24h_count"] == 4
    assert v1["vel_24h_amount_minor"] == 61000
    assert v1["local_day_count"] == 4

    v2 = api_client.get(
        "/v1/features/SUBJ-DST-FALL/velocity?as_of_utc=2026-11-01T06:30:00Z"
    ).json()
    assert v2["vel_1h_count"] == 1
    assert v2["vel_1h_amount_minor"] == 19000


def test_m4_dek_encryption_decryption_and_gdpr_erasure(api_client) -> None:
    pii_a = sample_pii("000-0")
    with get_session() as session:
        edges_before = session.execute(select(func.count(EntityEdge.id))).scalar_one()
        ring_before = score_entity_ring(session, "SUBJ-R000-1", max_depth=4)
        assert encrypt_subject_pii(session, "SUBJ-R000-0", pii_a)["encrypted"] is True
        assert encrypt_subject_pii(session, "SUBJ-R000-1", pii_a)["encrypted"] is True

        subj_a = session.get(Subject, "SUBJ-R000-0")
        subj_b = session.get(Subject, "SUBJ-R000-1")
        assert subj_a is not None and subj_b is not None
        assert subj_a.pii_plaintext_legacy is None
        assert subj_a.pii_ciphertext and b"example.invalid" not in subj_a.pii_ciphertext
        assert subj_a.pii_ciphertext != subj_b.pii_ciphertext
        assert decrypt_subject_pii(session, "SUBJ-R000-0") == pii_a

    ebody = api_client.post("/v1/subjects/SUBJ-R000-0/erase").json()
    assert ebody["erased"] is True and ebody["dek_shredded"] is True

    with get_session() as session:
        with pytest.raises(PermissionError):
            decrypt_subject_pii(session, "SUBJ-R000-0")

        subj_after = session.get(Subject, "SUBJ-R000-0")
        dek_after = session.get(SubjectDek, "SUBJ-R000-0")
        assert subj_after is not None and subj_after.erased is True
        assert subj_after.pii_plaintext_legacy is None and subj_after.pii_ciphertext == b""
        assert dek_after is not None and dek_after.shredded is True

        assert session.execute(select(func.count(EntityEdge.id))).scalar_one() == edges_before
        ring_after = score_entity_ring(session, "SUBJ-R000-1", max_depth=4)
        assert ring_after["ring_members"] == ring_before["ring_members"]
        assert ring_after["ring_score"] == ring_before["ring_score"]
        assert decrypt_subject_pii(session, "SUBJ-R000-1") == pii_a

    audit = api_client.get("/v1/audit/verify").json()
    assert audit["valid"] is True
    assert audit["broken_seq_ids"] == []
    assert audit["pii_leak_seq_ids"] == []


def test_m4_audit_chain_tamper_and_pii_rejection(seeded_db: dict) -> None:
    with get_session() as session:
        with pytest.raises(ValueError):
            append_audit_entry(
                session,
                event_type="BAD_EVENT",
                subject_token_id="tok_test",
                payload={"email": "leak@example.invalid"},
            )
        shred_subject_dek(session, "SUBJ-CLEAN-002", reason="gdpr_test")
        ok = verify_audit_chain(session)
        assert ok["valid"] is True and ok["entries_checked"] >= 2

        tail = session.execute(
            select(AuditChainEntry).order_by(AuditChainEntry.seq_id.desc()).limit(1)
        ).scalar_one()
        session.execute(
            text("UPDATE audit_chain SET payload_json = :p WHERE seq_id = :sid"),
            {"p": '{"tampered":true}', "sid": tail.seq_id},
        )
        session.flush()
        session.expire_all()
        bad = verify_audit_chain(session)
        assert bad["valid"] is False and tail.seq_id in bad["broken_seq_ids"]
        assert session.execute(select(func.count(ShadowDriftLog.id))).scalar_one() >= 0
