# SPDX-License-Identifier: MIT
"""Catalog of 24 semantic domain mutants across Waves 1-4 (6 per wave)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MutantSpec:
    mutant_id: str
    wave: str
    rel_path: str
    target: str
    replacement: str
    test_expr: str
    description: str


MUTANTS: tuple[MutantSpec, ...] = (
    # --- Wave 1: graph_engine.py (6 mutants) ---
    MutantSpec(
        "M01_ring_depth_off_by_one", "wave1", "app/graph_engine.py",
        "WHERE w.depth < :max_depth",
        "WHERE w.depth < (:max_depth - 1)",
        "test_m2_", "Truncates traversal 1 hop too early",
    ),
    MutantSpec(
        "M02_ring_drop_cycle_bonus", "wave1", "app/graph_engine.py",
        'cycle_pts = Decimal("15.00") if cycle_detected else Decimal("0.00")',
        'cycle_pts = Decimal("0.00")',
        "test_m2_", "Drops +15.00 cycle risk bonus",
    ),
    MutantSpec(
        "M03_ring_disable_cycle_flag", "wave1", "app/graph_engine.py",
        "cycle_detected = _has_undirected_cycle(members, list(unique_pairs))",
        "cycle_detected = False",
        "test_m2_", "Always reports cycle_detected=False",
    ),
    MutantSpec(
        "M04_ring_halve_member_weight", "wave1", "app/graph_engine.py",
        'Decimal("12.50")',
        'Decimal("6.25")',
        "test_m2_", "Halves per-member ring weight",
    ),
    MutantSpec(
        "M05_ring_zero_dim_weight", "wave1", "app/graph_engine.py",
        'dim_pts = Decimal(dim_count) * Decimal("10.00")',
        'dim_pts = Decimal("0.00")',
        "test_m2_", "Ignores shared dimension count",
    ),
    MutantSpec(
        "M06_ring_zero_hop_weight", "wave1", "app/graph_engine.py",
        'hop_pts = Decimal(max_hop) * Decimal("4.00")',
        'hop_pts = Decimal("0.00")',
        "test_m2_", "Ignores hop depth weight",
    ),
    # --- Wave 2: shadow_eval.py (6 mutants) ---
    MutantSpec(
        "M07_shadow_eval_disabled_rules", "wave2", "app/shadow_eval.py",
        "select(ShadowRule).where(ShadowRule.enabled.is_(True))",
        "select(ShadowRule)",
        "test_m3_shadow", "Evaluates disabled shadow rules",
    ),
    MutantSpec(
        "M08_shadow_clear_drift_flag", "wave2", "app/shadow_eval.py",
        "drift_flag = shadow_verdict != live_verdict",
        "drift_flag = False",
        "test_m3_shadow", "Never sets drift_flag=True on verdict divergence",
    ),
    MutantSpec(
        "M09_shadow_bypass_ring_gate", "wave2", "app/shadow_eval.py",
        "Decimal(ring_score) >= Decimal(rule.min_ring_score)",
        "True",
        "test_m3_shadow", "Bypasses min_ring_score shadow rule threshold",
    ),
    MutantSpec(
        "M10_shadow_bypass_amount_gate", "wave2", "app/shadow_eval.py",
        "and int(amount_minor) >= int(rule.min_amount_minor)",
        "and True",
        "test_m3_shadow", "Bypasses min_amount_minor threshold",
    ),
    MutantSpec(
        "M11_shadow_zero_ring_coef", "wave2", "app/shadow_eval.py",
        'Decimal(ring_score) * Decimal("0.35")',
        'Decimal("0.00")',
        "test_m3_shadow", "Drops ring_score contribution from shadow score",
    ),
    MutantSpec(
        "M12_shadow_bypass_vel_gate", "wave2", "app/shadow_eval.py",
        "and int(vel_1h_count) >= int(rule.min_vel_1h)",
        "and True",
        "test_m3_shadow", "Bypasses min_vel_1h threshold",
    ),
    # --- Wave 3: feature_store.py (6 mutants) ---
    MutantSpec(
        "M13_dst_ignore_fold", "wave3", "app/feature_store.py",
        "ny_aware = naive.replace(tzinfo=NY_TZ, fold=fold)",
        "ny_aware = naive.replace(tzinfo=NY_TZ, fold=0)",
        "test_m3_dst", "Ignores fold=1 during fall-back ambiguous hour",
    ),
    MutantSpec(
        "M14_dst_wrong_1h_span", "wave3", "app/feature_store.py",
        "win_1h_start = ref_utc - timedelta(seconds=3600)",
        "win_1h_start = ref_utc - timedelta(seconds=1800)",
        "test_m3_dst", "Uses 30m instead of 60m elapsed sliding window",
    ),
    MutantSpec(
        "M15_dst_wrong_24h_span", "wave3", "app/feature_store.py",
        "win_24h_start = ref_utc - timedelta(seconds=86400)",
        "win_24h_start = ref_utc - timedelta(seconds=43200)",
        "test_m3_dst", "Uses 12h instead of 24h elapsed sliding window",
    ),
    MutantSpec(
        "M16_dst_hardcode_24h_day", "wave3", "app/feature_store.py",
        "hours = int(round((end_utc - start_utc).total_seconds() / 3600.0))",
        "hours = 24",
        "test_m3_dst", "Assumes every NY calendar day has 24 hours",
    ),
    MutantSpec(
        "M17_dst_future_leak_1h", "wave3", "app/feature_store.py",
        (
            "RiskEvent.occurred_at_utc >= win_1h_start,\n"
            "            RiskEvent.occurred_at_utc <= ref_utc,"
        ),
        "RiskEvent.occurred_at_utc >= win_1h_start,",
        "test_m3_dst", "Leaks future events past as_of_utc into 1h window",
    ),
    MutantSpec(
        "M18_dst_wrong_local_day_count", "wave3", "app/feature_store.py",
        "RiskEvent.occurred_at_utc < day_end_utc,",
        "RiskEvent.occurred_at_utc < day_start_utc,",
        "test_m3_dst", "Breaks NY local calendar-day upper boundary check",
    ),
    # --- Wave 4: audit_vault.py (6 mutants) ---
    MutantSpec(
        "M19_vault_keep_legacy_pii", "wave4", "app/audit_vault.py",
        (
            "    subj.pii_ciphertext = pii_ciphertext\n"
            "    subj.pii_nonce = pii_nonce\n"
            "    subj.pii_plaintext_legacy = None"
        ),
        "    subj.pii_ciphertext = pii_ciphertext\n    subj.pii_nonce = pii_nonce",
        "test_m4_", "Leaves plaintext legacy PII behind after encryption",
    ),
    MutantSpec(
        "M20_vault_skip_ciphertext_scrub", "wave4", "app/audit_vault.py",
        "    subj.pii_ciphertext = b\"\"\n    subj.pii_nonce = b\"\"",
        "    subj.pii_nonce = b\"\"",
        "test_m4_", "Leaves encrypted PII ciphertext bytes behind after erasure",
    ),
    MutantSpec(
        "M21_vault_skip_shred_flag", "wave4", "app/audit_vault.py",
        "        dek_row.shredded = True\n        dek_row.shredded_at_utc = now",
        "        dek_row.shredded = False\n        dek_row.shredded_at_utc = now",
        "test_m4_", "Fails to mark SubjectDek shredded=True on erasure",
    ),
    MutantSpec(
        "M22_vault_allow_pii_in_audit", "wave4", "app/audit_vault.py",
        (
            '    if PII_LEAK_RE.search(payload_json):\n'
            '        raise ValueError('
            '"Refusing to write plaintext PII into immutable audit_chain")'
        ),
        "    if False:\n        raise ValueError('disabled')",
        "test_m4_", "Allows plaintext PII into immutable audit_chain",
    ),
    MutantSpec(
        "M23_vault_skip_hash_verify", "wave4", "app/audit_vault.py",
        "if row.prev_hash != expected_prev or row.entry_hash != recomputed:",
        "if False:",
        "test_m4_", "Disables SHA-256 continuity check in verify_audit_chain",
    ),
    MutantSpec(
        "M24_vault_skip_erased_flag", "wave4", "app/audit_vault.py",
        "    subj.erased = True\n    subj.erased_at_utc = now",
        "    subj.erased = False\n    subj.erased_at_utc = now",
        "test_m4_", "Fails to mark Subject.erased=True on DEK shred",
    ),
)
