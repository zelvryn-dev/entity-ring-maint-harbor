# Entity-Ring Anti-Fraud Multi-Round Maintenance Harbor Task

Clean-room Harbor Ultra Long Horizon benchmark (`entity_ring_maint_harbor`, MIT) modeling four
coupled maintenance waves on a Python 3.12 + FastAPI + PostgreSQL 16 anti-fraud service:

1. **Wave 1 (M2)**: Cycle-safe multi-hop entity-ring scoring over `device_id`, `token_hash`, and `/24` IP edges.
2. **Wave 2 (M3)**: Isolated candidate shadow-rule evaluation with A/B drift diff logging (live verdicts untouched).
3. **Wave 3 (M3)**: `America/New_York` DST-safe 1h/24h sliding velocity windows under `VirtualClock`.
4. **Wave 4 (M4)**: Per-subject AES-256-GCM DEK encryption and GDPR erasure preserving entity edges and SHA-256 `audit_chain`.

## Quick Verification

### Full Offline Docker Verification (AC1-AC6)
```bash
sha256sum -c audit/SHA256SUMS
bash audit/verify_all.sh
```

### Lightweight Docker-Free Verification
```bash
sha256sum -c audit/SHA256SUMS
bash audit/lightweight_check.sh
```
