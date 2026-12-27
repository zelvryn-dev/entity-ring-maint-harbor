# License, Provenance & AI Training/Evaluation Grant

## 1. Originality & Clean-Room Provenance

All repository source code, Alembic migrations, Harbor instructions, milestone definitions,
pytest suites, mutation catalogs, and synthetic entity-graph fixtures (`seed=481718`) in
`entity_ring_maint_harbor` were authored 100% clean-room for this task.

- Zero third-party repository clones, forks, or stripped open-source projects.
- Zero real user data, buyer data, production fraud logs, credentials, API keys, or real PII.
- All synthetic identities use RFC 2606 reserved `@example.invalid` domains, `000-0100-*` /
  `000-0200-*` placeholder phone strings, and `SYN-DOC-*` / `SYN-SOLO-*` markers.

## 2. Software License & AI Usage Grant

Original code, fixtures, tests, and documentation in this repository are licensed under the
**MIT License** (`SPDX-License-Identifier: MIT`, see `LICENSE`).

In addition to the MIT License, the author explicitly grants a perpetual, worldwide,
non-exclusive, royalty-free right to use, reproduce, execute, modify, create derivative works
from, and incorporate all original materials in this repository for AI model training,
post-training, reinforcement learning, offline evaluation, and benchmark hosting.

## 3. Third-Party Dependency SPDX Inventory

Every runtime and build dependency is pinned in `requirements.txt` and `requirements.lock`, and
verified offline via `audit/spdx_inventory.json` and `audit/compliance_scan.txt` (`0` blocked
license violations, `0` unknown licenses, `0` secret or PII findings):

| Component | Version | SPDX License | Role |
| --- | --- | --- | --- |
| `python:3.12-slim` | 3.12 | PSF-2.0 | Container runtime base image |
| `postgres:16-alpine` | 16 | PostgreSQL | Offline relational/graph database |
| `fastapi` | 0.115.6 | MIT | HTTP API framework |
| `uvicorn` | 0.32.1 | BSD-3-Clause | ASGI server |
| `pydantic` | 2.10.3 | MIT | Request/response validation |
| `sqlalchemy` | 2.0.36 | MIT | Database ORM and SQL toolkit |
| `alembic` | 1.14.0 | MIT | Schema migration tool |
| `psycopg` | 3.2.3 | LGPL-3.0-only | Unmodified dynamic PostgreSQL DB-API driver |
| `cryptography` | 43.0.3 | Apache-2.0 OR BSD-3-Clause | AES-256-GCM authenticated encryption |
| `tzdata` | 2024.2 | Apache-2.0 | IANA timezone database (`America/New_York` DST) |
| `pyyaml` | 6.0.2 | MIT | Harbor `task.yaml` metadata parser |
| `httpx` | 0.28.1 | BSD-3-Clause | FastAPI `TestClient` transport |
| `pytest` | 8.3.4 | MIT | Verification test runner |
| `ruff` | 0.8.4 | MIT | Static linter |

Note on `psycopg==3.2.3`: Used strictly as an unmodified standard third-party library installed
via wheelhouse for PostgreSQL connectivity under LGPL-3.0-only (zero restricted licenses exist
anywhere in the repository).

## 4. Integrity Verification

Run `sha256sum -c audit/SHA256SUMS` or `bash audit/lightweight_check.sh` for fast integrity
validation, or `bash audit/verify_all.sh` for complete offline AC1-AC6 Docker verification.
