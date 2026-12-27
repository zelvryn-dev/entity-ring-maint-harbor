# Entity-Ring Anti-Fraud Multi-Round Maintenance Task (`entity_ring_maint_harbor`)

## Objective

Maintain and evolve an existing Python 3.12 + FastAPI + PostgreSQL 16 anti-fraud decision service
(`environment/app/`) across four coupled engineering waves while keeping the frozen V1
`POST /v1/decide` verdict contract and SHA-256 `audit_chain` completely unbroken.

All runtime data, synthetic rings (`seed=481718`, 4,000 events, 180 entity rings), and tests
execute 100% offline inside the local Docker Compose internal bridge with zero external services.

## Frozen V1 Contract (Must Not Regress)

- `POST /v1/decide` accepts `{event_id, subject_id, device_id, token_hash, ip_prefix_24, amount_minor, currency, occurred_at_utc?}`.
- Live scoring and live verdict (`approve`, `review`, `decline`) remain strictly determined by the
  existing V1 formula in `app/decision_api.py` (`compute_v1_decision`). Candidate shadow rules
  MUST NEVER mutate `live_score` or `live_verdict`.
- Every decision appends a non-PII SHA-256 hash-chained row into `audit_chain` keyed by
  `subject_token_id` (never plaintext PII).
- Response MUST keep V1 keys: `event_id`, `subject_token_id`, `live_score`, `live_verdict`,
  `decision_version` (`"v1"`), `audit_seq_id`, `audit_hash`.

## Four Coupled Maintenance Waves

### Wave 1: Cycle-Safe Multi-Hop Entity-Ring Scoring (`environment/app/graph_engine.py`)

Implement `score_entity_ring(session, subject_id, max_depth=4) -> dict`:
- Traverse undirected links (`src_subject_id` <-> `dst_subject_id`) in `entity_edges` across
  `edge_type` in `("device_id", "token_hash", "ip_prefix_24")` up to `max_depth` hops
  (using either a bounded Postgres `WITH RECURSIVE` CTE with path cycle-guard or an equivalent
  cycle-safe bounded BFS).
- Validate `1 <= max_depth <= 8` (raise `ValueError` otherwise).
- Must terminate deterministically on cyclic graphs (e.g., A -> B -> C -> A) and detect whether
  the reachable subgraph contains a cycle (`cycle_detected: bool`, simple cycle of length >= 3).
- Return:
  - `subject_id`: str
  - `ring_members`: sorted list of distinct reached `subject_id` strings (including root)
  - `max_hop`: int (`0 <= max_hop <= max_depth`)
  - `edge_count`: int (number of unique undirected edges inside the reached induced subgraph)
  - `shared_dimensions`: sorted list of distinct `edge_type` values in the reached subgraph
  - `cycle_detected`: bool
  - `ring_score`: `Decimal` quantized to `0.01`, capped at `100.00`:
    - `member_pts = min(Decimal("45.00"), Decimal(max(0, len(ring_members) - 1)) * Decimal("12.50"))`
    - `dim_pts = Decimal(len(shared_dimensions)) * Decimal("10.00")`
    - `hop_pts = Decimal(max_hop) * Decimal("4.00")`
    - `cycle_pts = Decimal("15.00") if cycle_detected else Decimal("0.00")`
    - `ring_score = min(Decimal("100.00"), (member_pts + dim_pts + hop_pts + cycle_pts).quantize(Decimal("0.01")))`

### Wave 2: Isolated Shadow-Rule Rollout & A/B Drift Diffing (`environment/app/shadow_eval.py`)

Implement `evaluate_shadow_rules(session, event_id, subject_id, subject_token_id, amount_minor, live_score, live_verdict, ring_score, vel_1h_count, vel_24h_count, evaluated_at_utc=None) -> list[dict]`:
- Read all enabled `ShadowRule` rows ordered by `rule_id`.
- Compute deterministic candidate shadow score:
  `shadow_score = min(Decimal("100.00"), (Decimal(live_score) + Decimal(ring_score) * Decimal("0.35") + Decimal(vel_1h_count) * Decimal("5.00")).quantize(Decimal("0.01")))`.
- If `ring_score >= rule.min_ring_score` and `vel_1h_count >= rule.min_vel_1h` and
  `vel_24h_count >= rule.min_vel_24h` and `amount_minor >= rule.min_amount_minor`,
  `shadow_verdict = rule.candidate_verdict`; otherwise `shadow_verdict = live_verdict`.
- Persist a `ShadowDriftLog` record (`score_delta = shadow_score - Decimal(live_score)`,
  `drift_flag = (shadow_verdict != live_verdict)`).
- Strict isolation: NEVER alter `risk_events.live_verdict`, `risk_events.live_score`, or the
  HTTP response's `live_verdict`.
- Wire `POST /v1/decide` to invoke Waves 1-3 and expose `POST /v1/shadow/rules` and `GET /v1/shadow/drift`.

### Wave 3: `America/New_York` DST-Safe Sliding Velocity Windows (`environment/app/feature_store.py`)

Implement `compute_dst_velocity(session, subject_id, as_of_utc=None) -> dict`:
- Normalize `as_of_utc` to timezone-aware UTC (defaulting to `VirtualClock.now_utc()`).
- Compute exact elapsed sliding windows using UTC instants (`[as_of_utc - 3600s, as_of_utc]`
  and `[as_of_utc - 86400s, as_of_utc]`) so DST spring-forward gaps (`2026-03-08 02:00 -> 03:00`
  America/New_York, 23h local day) and fall-back folds (`2026-11-01 01:00..02:00` America/New_York,
  25h local day, `fold=0` vs `fold=1`) never drop or double-count events.
- Compute local-day boundaries in `ZoneInfo("America/New_York")` (`00:00` local to next day `00:00`
  local converted to UTC) to report:
  - `subject_id`, `as_of_utc` (ISO-8601), `as_of_ny` (ISO-8601)
  - `vel_1h_count`, `vel_24h_count`, `vel_1h_amount_minor`, `vel_24h_amount_minor`
  - `local_day_hours` (`23`, `24`, or `25`), `dst_transition` (`"spring_forward"`, `"fall_back"`, or `"normal"`)
  - `ny_fold` (`0` or `1`), `local_day_count` (events strictly inside `[local_day_start_utc, local_day_end_utc)`).
- Also implement `parse_ny_local_to_utc(local_iso_naive: str, fold: int = 0) -> datetime` for
  explicit disambiguation of repeated fall-back wall-clock timestamps (raise `ValueError` if
  `fold not in (0, 1)` or if `local_iso_naive` already has a timezone offset).

### Wave 4: Graph-Wide GDPR Per-Subject AES-256-GCM DEK Erasure (`environment/app/audit_vault.py`)

Implement:
- Update `append_audit_entry` so it rejects plaintext PII markers (`"email"`, `"phone"`,
  `"full_name"`, `"doc_ref"`, `@example.invalid`, `SYN-DOC-`, `SYN-SOLO-`) in `payload_json`
  by raising `ValueError`.
- `encrypt_subject_pii(session, subject_id, pii_payload: dict) -> dict`: generates a unique
  32-byte per-subject DEK, wraps it under `ENTITY_RING_KEK_HEX` with `AESGCM`, encrypts canonical
  UTF-8 JSON `pii_payload` under the DEK with `AESGCM`, stores `pii_ciphertext` + `pii_nonce`,
  clears `pii_plaintext_legacy = None`, upserts `SubjectDek(shredded=False)`, and returns
  `{"subject_id": subject_id, "encrypted": True, "ciphertext_bytes": len(pii_ciphertext)}`.
- `decrypt_subject_pii(session, subject_id) -> dict`: unwraps DEK and decrypts PII; raises
  `PermissionError` if the subject is erased or DEK is shredded.
- `shred_subject_dek(session, subject_id, reason: str = "gdpr_erasure") -> dict`:
  - Irreversibly overwrites `subject_deks.wrapped_dek = b""`, `wrap_nonce = b""`, `shredded = True`.
  - Scrubs `subjects.pii_ciphertext = b""`, `pii_nonce = b""`, `pii_plaintext_legacy = None`, `erased = True`.
  - Preserves ALL `entity_edges` and `risk_events` (`subject_token_id`) so fraud-ring scoring
    remains accurate across erased subjects.
  - Appends a non-PII `GDPR_DEK_ERASED` record (keyed only by `subject_token_id`) to `audit_chain`
    and returns `{"subject_id", "subject_token_id", "erased": True, "dek_shredded": True, "audit_seq_id", "audit_hash"}`.
- `verify_audit_chain(session) -> dict`: recomputes every `SHA-256` link from `GENESIS` to tail,
  checks zero plaintext PII markers in `audit_chain.payload_json`, and returns
  `{valid, entries_checked, broken_seq_ids, pii_leak_seq_ids}`.

## Alembic & Environment Constraints

- Include Alembic migration `0002_wave_indexes.py` adding helpful indexes on `entity_edges`,
  `risk_events`, and `shadow_drift_logs` while preserving `0001_baseline_schema.py` cleanly.
- Do not modify files outside `environment/`. Do not access `/tests`, `/solution`, or `/checkpoints`.
- Keep all code `ruff check` clean (line length <= 100) and strictly offline.
