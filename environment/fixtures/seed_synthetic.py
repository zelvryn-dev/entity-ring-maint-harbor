# SPDX-License-Identifier: MIT
"""Deterministic synthetic fixture seeder (seed=481718: 180 rings, 4,000 events, DST cases)."""
from __future__ import annotations

import hashlib
import json
import random
from datetime import timedelta
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.audit_vault import GENESIS_HASH, compute_entry_hash
from app.db import get_database_url, get_session, reset_schema
from app.decision_api import compute_v1_decision
from fixtures.ring_builders import (
    BASE_EPOCH,
    build_default_shadow_rules,
    build_dst_events,
    build_ring_entities,
    build_standalone_subjects,
    subj_token,
)

SEED = 481718
RING_COUNT = 180
EVENT_COUNT = 4000


def run_alembic_upgrade() -> None:
    env_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(env_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(env_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_database_url())
    command.upgrade(cfg, "head")


def generate_dataset(seed: int = SEED) -> dict[str, Any]:
    rng = random.Random(seed)
    ring_subjects, edges, ring_members_map = build_ring_entities(rng, RING_COUNT)
    subjects = ring_subjects + build_standalone_subjects()
    subj_tier = {s["subject_id"]: s["risk_tier"] for s in subjects}

    events = build_dst_events(subj_tier)
    all_sids = [s["subject_id"] for s in subjects if not s["subject_id"].startswith("SUBJ-DST-")]
    sid_to_ring = {m: rid for rid, mems in ring_members_map.items() for m in mems}
    for idx in range(EVENT_COUNT - len(events)):
        sid = all_sids[idx % len(all_sids)]
        rid = sid_to_ring.get(sid)
        amt = rng.randint(500, 180000)
        ts = BASE_EPOCH + timedelta(seconds=rng.randint(0, 6 * 86400))
        sc, vd = compute_v1_decision(amt, subj_tier[sid])
        events.append({
            "event_id": f"EVT-{idx:05d}",
            "subject_id": sid,
            "subject_token_id": subj_token(sid),
            "device_id": f"dev-{(rid or sid).lower()}",
            "token_hash": f"th_{hashlib.sha256((rid or sid).encode()).hexdigest()[:16]}",
            "ip_prefix_24": f"203.0.113.{idx % 250}/24",
            "amount_minor": amt,
            "currency": rng.choice(("USD", "EUR", "GBP")),
            "ring_id": rid,
            "occurred_at_utc": ts,
            "live_score": sc,
            "live_verdict": vd,
        })

    shadow_rules = build_default_shadow_rules()
    digest_payload = json.dumps(
        {
            "seed": seed,
            "subjects": [
                (s["subject_id"], s["subject_token_id"], s["risk_tier"]) for s in subjects
            ],
            "edges": [
                (e["src_subject_id"], e["dst_subject_id"], e["edge_type"], e["shared_key"])
                for e in edges
            ],
            "events": [
                (
                    e["event_id"],
                    e["subject_id"],
                    e["amount_minor"],
                    e["occurred_at_utc"].isoformat(),
                )
                for e in events
            ],
        },
        separators=(",", ":"),
        ensure_ascii=True,
    )
    fingerprint = hashlib.sha256(digest_payload.encode("utf-8")).hexdigest()
    return {
        "subjects": subjects,
        "edges": edges,
        "events": events,
        "shadow_rules": shadow_rules,
        "fingerprint_sha256": fingerprint,
    }


def reset_and_seed(seed: int = SEED) -> dict[str, Any]:
    reset_schema()
    run_alembic_upgrade()
    ds = generate_dataset(seed=seed)

    with get_session() as session:
        session.execute(
            text(
                "INSERT INTO subjects (subject_id, subject_token_id, risk_tier, "
                "pii_plaintext_legacy, erased, created_at_utc) VALUES (:subject_id, "
                ":subject_token_id, :risk_tier, :pii_plaintext_legacy, :erased, :created_at_utc)"
            ),
            ds["subjects"],
        )
        session.execute(
            text(
                "INSERT INTO entity_edges (src_subject_id, dst_subject_id, edge_type, shared_key, "
                "weight, created_at_utc) VALUES (:src_subject_id, :dst_subject_id, :edge_type, "
                ":shared_key, :weight, :created_at_utc)"
            ),
            ds["edges"],
        )
        session.execute(
            text(
                "INSERT INTO risk_events (event_id, subject_id, subject_token_id, device_id, "
                "token_hash, ip_prefix_24, amount_minor, currency, ring_id, occurred_at_utc, "
                "live_score, live_verdict) VALUES (:event_id, :subject_id, :subject_token_id, "
                ":device_id, :token_hash, :ip_prefix_24, :amount_minor, :currency, :ring_id, "
                ":occurred_at_utc, :live_score, :live_verdict)"
            ),
            ds["events"],
        )
        session.execute(
            text(
                "INSERT INTO shadow_rules (rule_id, name, min_ring_score, min_vel_1h, min_vel_24h, "
                "min_amount_minor, candidate_verdict, enabled, created_at_utc) VALUES "
                "(:rule_id, :name, :min_ring_score, :min_vel_1h, :min_vel_24h, :min_amount_minor, "
                ":candidate_verdict, :enabled, :created_at_utc)"
            ),
            ds["shadow_rules"],
        )
        genesis_payload = json.dumps(
            {"seed": seed, "ring_count": RING_COUNT, "events": EVENT_COUNT},
            sort_keys=True,
            separators=(",", ":"),
        )
        genesis_hash = compute_entry_hash(
            GENESIS_HASH, "GENESIS_SEED", "tok_system_genesis", genesis_payload
        )
        session.execute(
            text(
                "INSERT INTO audit_chain (event_type, subject_token_id, payload_json, prev_hash, "
                "entry_hash, created_at_utc) VALUES (:et, :tok, :pj, :ph, :eh, :ts)"
            ),
            {
                "et": "GENESIS_SEED",
                "tok": "tok_system_genesis",
                "pj": genesis_payload,
                "ph": GENESIS_HASH,
                "eh": genesis_hash,
                "ts": BASE_EPOCH,
            },
        )
    return {
        "seed": seed,
        "subjects": len(ds["subjects"]),
        "rings": RING_COUNT,
        "edges": len(ds["edges"]),
        "events": len(ds["events"]),
        "shadow_rules": len(ds["shadow_rules"]),
        "fingerprint_sha256": ds["fingerprint_sha256"],
    }


if __name__ == "__main__":
    print(json.dumps(reset_and_seed(SEED), indent=2, sort_keys=True))
