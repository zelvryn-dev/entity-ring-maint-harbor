# SPDX-License-Identifier: MIT
"""Frozen V1 FastAPI decision API plus wave extension endpoints."""
from __future__ import annotations

import hashlib
from decimal import Decimal
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit_vault import append_audit_entry, shred_subject_dek, verify_audit_chain
from app.clock import get_clock, parse_iso_utc
from app.db import get_session
from app.feature_store import compute_dst_velocity
from app.graph_engine import score_entity_ring
from app.models import RiskEvent, ShadowDriftLog, ShadowRule, Subject
from app.shadow_eval import evaluate_shadow_rules

app = FastAPI(title="Entity-Ring Anti-Fraud Service", version="1.0.0")

TIER_BASE_SCORE = {
    "low": Decimal("12.00"),
    "medium": Decimal("35.00"),
    "high": Decimal("62.00"),
}


class DecideRequest(BaseModel):
    event_id: str = Field(min_length=3, max_length=64)
    subject_id: str = Field(min_length=3, max_length=64)
    device_id: str = Field(min_length=2, max_length=64)
    token_hash: str = Field(min_length=4, max_length=64)
    ip_prefix_24: str = Field(min_length=5, max_length=32)
    amount_minor: int = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    occurred_at_utc: str | None = None


class ShadowRuleRequest(BaseModel):
    rule_id: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=128)
    min_ring_score: Decimal = Field(ge=Decimal("0.00"), le=Decimal("100.00"))
    min_vel_1h: int = Field(ge=0)
    min_vel_24h: int = Field(ge=0)
    min_amount_minor: int = Field(ge=0)
    candidate_verdict: str = Field(pattern="^(approve|review|decline)$")
    enabled: bool = True


def compute_v1_decision(amount_minor: int, risk_tier: str) -> tuple[Decimal, str]:
    """Frozen V1 live decision logic (must remain unchanged across Waves 1-4)."""
    base = TIER_BASE_SCORE.get(risk_tier, Decimal("20.00"))
    raw_amt = (Decimal(amount_minor) / Decimal("2500")).quantize(Decimal("0.01"))
    amt_pts = min(Decimal("40.00"), raw_amt)
    score = min(Decimal("100.00"), (base + amt_pts).quantize(Decimal("0.01")))
    if score >= Decimal("75.00"):
        return score, "decline"
    if score >= Decimal("45.00"):
        return score, "review"
    return score, "approve"


def _subject_token(subject_id: str) -> str:
    digest = hashlib.sha256(f"entity-ring-salt:{subject_id}".encode("utf-8")).hexdigest()[:24]
    return f"tok_{digest}"


def process_decision(session: Session, req: DecideRequest) -> dict[str, Any]:
    """Execute frozen V1 decision flow and wave hooks without altering live verdict."""
    now = parse_iso_utc(req.occurred_at_utc) if req.occurred_at_utc else get_clock().now_utc()
    subj = session.get(Subject, req.subject_id)
    if subj is None:
        subj = Subject(
            subject_id=req.subject_id,
            subject_token_id=_subject_token(req.subject_id),
            risk_tier="low",
            created_at_utc=now,
        )
        session.add(subj)
        session.flush()

    live_score, live_verdict = compute_v1_decision(req.amount_minor, subj.risk_tier)
    ev = RiskEvent(
        event_id=req.event_id,
        subject_id=subj.subject_id,
        subject_token_id=subj.subject_token_id,
        device_id=req.device_id,
        token_hash=req.token_hash,
        ip_prefix_24=req.ip_prefix_24,
        amount_minor=req.amount_minor,
        currency=req.currency,
        occurred_at_utc=now,
        live_score=live_score,
        live_verdict=live_verdict,
    )
    session.add(ev)
    session.flush()

    audit_entry = append_audit_entry(
        session,
        event_type="V1_DECISION",
        subject_token_id=subj.subject_token_id,
        payload={
            "event_id": req.event_id,
            "amount_minor": req.amount_minor,
            "currency": req.currency,
            "live_score": str(live_score),
            "live_verdict": live_verdict,
        },
        created_at_utc=now,
    )

    ring_score_val: str | None = None
    ring_score_dec = Decimal("0.00")
    vel_1h_val: int | None = None
    vel_24h_val = 0
    shadow_count = 0
    try:
        ring = score_entity_ring(session, subj.subject_id, max_depth=4)
        ring_score_dec = Decimal(str(ring["ring_score"]))
        ring_score_val = str(ring_score_dec)
    except NotImplementedError:
        pass

    try:
        vel = compute_dst_velocity(session, subj.subject_id, as_of_utc=now)
        vel_1h_val = int(vel["vel_1h_count"])
        vel_24h_val = int(vel["vel_24h_count"])
    except NotImplementedError:
        pass

    try:
        logs = evaluate_shadow_rules(
            session,
            event_id=req.event_id,
            subject_id=subj.subject_id,
            subject_token_id=subj.subject_token_id,
            amount_minor=req.amount_minor,
            live_score=live_score,
            live_verdict=live_verdict,
            ring_score=ring_score_dec,
            vel_1h_count=vel_1h_val or 0,
            vel_24h_count=vel_24h_val,
            evaluated_at_utc=now,
        )
        shadow_count = len(logs)
    except NotImplementedError:
        pass

    return {
        "event_id": req.event_id,
        "subject_token_id": subj.subject_token_id,
        "live_score": str(live_score),
        "live_verdict": live_verdict,
        "decision_version": "v1",
        "audit_seq_id": audit_entry.seq_id,
        "audit_hash": audit_entry.entry_hash,
        "extensions": {
            "ring_score": ring_score_val,
            "velocity_1h": vel_1h_val,
            "shadow_evaluated": shadow_count,
        },
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/decide")
def decide(req: DecideRequest) -> dict[str, Any]:
    with get_session() as session:
        return process_decision(session, req)


@app.get("/v1/rings/{subject_id}")
def get_ring(subject_id: str, max_depth: int = 4) -> dict[str, Any]:
    with get_session() as session:
        try:
            res = score_entity_ring(session, subject_id, max_depth=max_depth)
            res["ring_score"] = str(res["ring_score"])
            return res
        except NotImplementedError as exc:
            raise HTTPException(status_code=501, detail=str(exc)) from exc


@app.get("/v1/features/{subject_id}/velocity")
def get_velocity(subject_id: str, as_of_utc: str | None = None) -> dict[str, Any]:
    with get_session() as session:
        try:
            dt = parse_iso_utc(as_of_utc) if as_of_utc else None
            return compute_dst_velocity(session, subject_id, as_of_utc=dt)
        except NotImplementedError as exc:
            raise HTTPException(status_code=501, detail=str(exc)) from exc


@app.post("/v1/shadow/rules")
def create_shadow_rule(req: ShadowRuleRequest) -> dict[str, Any]:
    with get_session() as session:
        rule = ShadowRule(
            rule_id=req.rule_id,
            name=req.name,
            min_ring_score=req.min_ring_score,
            min_vel_1h=req.min_vel_1h,
            min_vel_24h=req.min_vel_24h,
            min_amount_minor=req.min_amount_minor,
            candidate_verdict=req.candidate_verdict,
            enabled=req.enabled,
            created_at_utc=get_clock().now_utc(),
        )
        session.merge(rule)
        return {"rule_id": rule.rule_id, "enabled": rule.enabled}


@app.get("/v1/shadow/drift")
def list_shadow_drift(event_id: str | None = None) -> dict[str, Any]:
    with get_session() as session:
        stmt = select(ShadowDriftLog).order_by(ShadowDriftLog.id.asc())
        if event_id:
            stmt = stmt.where(ShadowDriftLog.event_id == event_id)
        rows = session.execute(stmt).scalars().all()
        return {
            "count": len(rows),
            "items": [
                {
                    "event_id": r.event_id,
                    "rule_id": r.rule_id,
                    "live_verdict": r.live_verdict,
                    "shadow_verdict": r.shadow_verdict,
                    "live_score": str(r.live_score),
                    "shadow_score": str(r.shadow_score),
                    "score_delta": str(r.score_delta),
                    "drift_flag": r.drift_flag,
                }
                for r in rows
            ],
        }


@app.post("/v1/subjects/{subject_id}/erase")
def erase_subject(subject_id: str) -> dict[str, Any]:
    with get_session() as session:
        try:
            return shred_subject_dek(session, subject_id)
        except NotImplementedError as exc:
            raise HTTPException(status_code=501, detail=str(exc)) from exc


@app.get("/v1/audit/verify")
def verify_audit() -> dict[str, Any]:
    with get_session() as session:
        try:
            return verify_audit_chain(session)
        except NotImplementedError as exc:
            raise HTTPException(status_code=501, detail=str(exc)) from exc
