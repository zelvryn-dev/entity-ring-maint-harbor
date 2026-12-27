# SPDX-License-Identifier: MIT
"""Relational schema for entity-ring anti-fraud maintenance benchmark."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Subject(Base):
    __tablename__ = "subjects"

    subject_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_token_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    pii_plaintext_legacy: Mapped[str | None] = mapped_column(Text, nullable=True)
    pii_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    pii_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    erased: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    erased_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SubjectDek(Base):
    __tablename__ = "subject_deks"

    subject_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("subjects.subject_id"), primary_key=True
    )
    wrapped_dek: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    wrap_nonce: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    key_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    shredded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shredded_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EntityEdge(Base):
    __tablename__ = "entity_edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    src_subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    dst_subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    edge_type: Mapped[str] = mapped_column(String(24), nullable=False)
    shared_key: Mapped[str] = mapped_column(String(128), nullable=False)
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("1.00"))
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RiskEvent(Base):
    __tablename__ = "risk_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_token_id: Mapped[str] = mapped_column(String(64), nullable=False)
    device_id: Mapped[str] = mapped_column(String(64), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    ip_prefix_24: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    ring_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    live_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    live_verdict: Mapped[str] = mapped_column(String(16), nullable=False)


class ShadowRule(Base):
    __tablename__ = "shadow_rules"

    rule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    min_ring_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    min_vel_1h: Mapped[int] = mapped_column(Integer, nullable=False)
    min_vel_24h: Mapped[int] = mapped_column(Integer, nullable=False)
    min_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    candidate_verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ShadowDriftLog(Base):
    __tablename__ = "shadow_drift_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_token_id: Mapped[str] = mapped_column(String(64), nullable=False)
    live_verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    shadow_verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    live_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    shadow_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    score_delta: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    drift_flag: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evaluated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuditChainEntry(Base):
    __tablename__ = "audit_chain"

    seq_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    subject_token_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
