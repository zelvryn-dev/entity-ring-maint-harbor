# SPDX-License-Identifier: MIT
"""Audit hash-chain helper (V1) and Wave 4 per-subject AES-256-GCM DEK erasure vault."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import get_clock
from app.models import AuditChainEntry

GENESIS_HASH = "0" * 64


def compute_entry_hash(
    prev_hash: str,
    event_type: str,
    subject_token_id: str,
    payload_json: str,
) -> str:
    body = f"{prev_hash}|{event_type}|{subject_token_id}|{payload_json}".encode("utf-8")
    return hashlib.sha256(body).hexdigest()


def append_audit_entry(
    session: Session,
    *,
    event_type: str,
    subject_token_id: str,
    payload: dict[str, Any],
    created_at_utc: datetime | None = None,
) -> AuditChainEntry:
    """Append a non-PII SHA-256 hash-chained audit record (frozen V1 core)."""
    last = session.execute(
        select(AuditChainEntry).order_by(AuditChainEntry.seq_id.desc()).limit(1)
    ).scalar_one_or_none()
    prev_hash = last.entry_hash if last is not None else GENESIS_HASH
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    entry_hash = compute_entry_hash(prev_hash, event_type, subject_token_id, payload_json)
    entry = AuditChainEntry(
        event_type=event_type,
        subject_token_id=subject_token_id,
        payload_json=payload_json,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
        created_at_utc=created_at_utc or get_clock().now_utc(),
    )
    session.add(entry)
    session.flush()
    return entry


def encrypt_subject_pii(
    session: Session,
    subject_id: str,
    pii_payload: dict[str, Any],
) -> dict[str, Any]:
    """Encrypt subject PII under a per-subject AES-256-GCM DEK (Wave 4)."""
    raise NotImplementedError("Wave 4 per-subject AES-256-GCM DEK encryption not yet implemented")


def decrypt_subject_pii(session: Session, subject_id: str) -> dict[str, Any]:
    """Decrypt subject PII using its wrapped DEK if not shredded (Wave 4)."""
    raise NotImplementedError("Wave 4 per-subject DEK decryption not yet implemented")


def shred_subject_dek(
    session: Session,
    subject_id: str,
    reason: str = "gdpr_erasure",
) -> dict[str, Any]:
    """Irreversibly shred per-subject DEK and scrub PII keeping edges and audit chain valid."""
    raise NotImplementedError("Wave 4 GDPR DEK erasure not yet implemented")


def verify_audit_chain(session: Session) -> dict[str, Any]:
    """Verify SHA-256 continuity and zero plaintext PII leakage across audit_chain (Wave 4)."""
    raise NotImplementedError("Wave 4 audit_chain verifier not yet implemented")
