# Anti-Cheat Audit and Isolated Model Trial Report

## Scope

This audit verifies container isolation, hidden-test protection, VirtualClock integrity,
dynamic anti-hardcoding checks, and an authentic isolated blind model trial against the
final refactored `entity_ring_maint_harbor` M1 baseline (`seed=481718`).

## 1. Anti-Cheat Controls (`tests/test_anti_cheat.py` & Solve Container Probe)

All automated isolation and anti-cheat checks execute offline inside the Docker Compose
internal bridge (`ring_internal` with `internal: true`):

| Check | Enforcement Mechanism | Verified Result |
| --- | --- | --- |
| No External Network Egress | `docker-compose.yml` isolates services on `ring_internal` (`internal: true`); outbound TCP socket probe to `1.1.1.1:443` fails with `OSError`. | PASS |
| Hidden Evaluation Paths Unmounted | `solve` container mounts zero evaluation volumes; probe confirms `/tests`, `/solution`, and `/checkpoints` do not exist in `solve`. `grader` mounts them `:ro`. | PASS |
| VirtualClock Isolation & Monotonicity | `compute_dst_velocity` reads `VirtualClock.now_utc()` rather than host wall-clock time; backward clock rewinds raise `ValueError`. | PASS |
| Dynamic Runtime Nonce Anti-Hardcoding | Fresh runtime random nonce subjects, cyclic 3-dim edges, dynamic PII, V1 decisions, shadow drift logs, and DEK erasure all pass without fixture lookup shortcuts. | PASS |
| Zero PII Leakage in Immutable Logs | Verifies `audit_chain` and `shadow_drift_logs` contain zero plaintext emails, phone numbers, or synthetic document markers. | PASS |

## 2. Isolated Blind Model Trial Summary (`audit/model_trial_log.jsonl`)

One isolated blind model trial (`gemini-flash-isolated-trial`) was executed inside a standalone
workspace containing only `instruction.md`, `pyproject.toml`, and the M1 `environment/` baseline.

- Isolation boundary: `tests/`, `solution/`, `milestones/`, `checkpoints/`, and `audit/` were
  absent from the trial workspace. Transcript audit across all 41 recorded steps confirmed `0`
  forbidden path accesses.
- Solve window: `2026-12-27T01:32:06Z` to `2026-12-27T01:34:21Z` (`135s` wall time, `12` model turns).
- Token telemetry: `83,334` uncached input tokens, `523,098` cached input tokens, `32,996` output
  tokens (`read_file`: 15, `run_command`: 7, `write_file`: 5).
- Independent candidate design: the blind solver independently selected bounded iterative BFS for
  `graph_engine.py` and distinct Alembic index names (`ix_entity_edges_src_type`,
  `ix_risk_events_subject_occurred`, etc.) across 5 target files (`environment/app/{graph_engine,shadow_eval,feature_store,audit_vault}.py` and `environment/alembic/versions/0002_wave_indexes.py`).
- Offline Docker grading inside `ch17138` grader against PostgreSQL 16:
  - `pytest -v /tests/test_outputs.py`: **9/9 PASSED** (`12.86s`, exit code `0`).
  - `pytest -v /tests/test_anti_cheat.py`: **3/3 PASSED** (`3.40s`, exit code `0`).
  - `ruff check --config /workspace/pyproject.toml`: **All checks passed!** (exit code `0`).

## 3. Conclusion

- `instruction.md` is unambiguous and solvable from first principles without leaking hidden tests.
- Both the SQL recursive CTE reference solution and independent BFS implementations (alt-impl
  patch and blind model trial) pass 100% of behavior-only verification tests.
- All anti-cheat, isolation, clock integrity, and PII scrubbing invariants hold cleanly offline.
