# SPDX-License-Identifier: MIT
"""Baseline M1 schema for entity-ring anti-fraud maintenance task."""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_baseline_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subjects",
        sa.Column("subject_id", sa.String(64), primary_key=True),
        sa.Column("subject_token_id", sa.String(64), nullable=False, unique=True),
        sa.Column("risk_tier", sa.String(16), nullable=False, server_default="low"),
        sa.Column("pii_plaintext_legacy", sa.Text(), nullable=True),
        sa.Column("pii_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column("pii_nonce", sa.LargeBinary(), nullable=True),
        sa.Column("erased", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("erased_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "subject_deks",
        sa.Column(
            "subject_id",
            sa.String(64),
            sa.ForeignKey("subjects.subject_id"),
            primary_key=True,
        ),
        sa.Column("wrapped_dek", sa.LargeBinary(), nullable=True),
        sa.Column("wrap_nonce", sa.LargeBinary(), nullable=True),
        sa.Column("key_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("shredded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("shredded_at_utc", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "entity_edges",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("src_subject_id", sa.String(64), nullable=False),
        sa.Column("dst_subject_id", sa.String(64), nullable=False),
        sa.Column("edge_type", sa.String(24), nullable=False),
        sa.Column("shared_key", sa.String(128), nullable=False),
        sa.Column("weight", sa.Numeric(6, 2), nullable=False, server_default="1.00"),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "risk_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("subject_id", sa.String(64), nullable=False),
        sa.Column("subject_token_id", sa.String(64), nullable=False),
        sa.Column("device_id", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("ip_prefix_24", sa.String(32), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="USD"),
        sa.Column("ring_id", sa.String(32), nullable=True),
        sa.Column("occurred_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("live_score", sa.Numeric(6, 2), nullable=False),
        sa.Column("live_verdict", sa.String(16), nullable=False),
    )
    op.create_table(
        "shadow_rules",
        sa.Column("rule_id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("min_ring_score", sa.Numeric(6, 2), nullable=False),
        sa.Column("min_vel_1h", sa.Integer(), nullable=False),
        sa.Column("min_vel_24h", sa.Integer(), nullable=False),
        sa.Column("min_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("candidate_verdict", sa.String(16), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "shadow_drift_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("subject_token_id", sa.String(64), nullable=False),
        sa.Column("live_verdict", sa.String(16), nullable=False),
        sa.Column("shadow_verdict", sa.String(16), nullable=False),
        sa.Column("live_score", sa.Numeric(6, 2), nullable=False),
        sa.Column("shadow_score", sa.Numeric(6, 2), nullable=False),
        sa.Column("score_delta", sa.Numeric(6, 2), nullable=False),
        sa.Column("drift_flag", sa.Boolean(), nullable=False),
        sa.Column("evaluated_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "audit_chain",
        sa.Column("seq_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("subject_token_id", sa.String(64), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("prev_hash", sa.String(64), nullable=False),
        sa.Column("entry_hash", sa.String(64), nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for tbl in (
        "audit_chain",
        "shadow_drift_logs",
        "shadow_rules",
        "risk_events",
        "entity_edges",
        "subject_deks",
        "subjects",
    ):
        op.drop_table(tbl)
