# CreditLens Architecture Documentation

> **Prototype notice:** CreditLens is trained on a synthetic dataset (`backend/data/creditguard_synthetic_credit_risk_dataset.csv`, 8,000 rows, 50/50 split). It is designed for demonstration, education, and architectural review — not for real-world lending decisions.

## System Overview

CreditLens is an explainable, fairness-audited credit-risk scorecard platform consisting of:

- A **React 19 single-page application** (`frontend/`) with role-gated Employee and Customer portals (`HashRouter`, `RequireRole`).
- A **Flask REST API** (`backend/app.py`) providing authentication with token revocation, RBAC, input validation, idempotent assessment persistence, immutable audit logging, CSV export, maker-checker manual reviews, queued SMTP email delivery, structured JSON logging, and liveness/readiness probes.
- An **in-process ML Scoring, Scorecard & XAI engine** (`backend/scoring.py`) that loads a checksum-verified scikit-learn pipeline (`backend/models/credit_risk_model.pkl`), engineers features without protected attributes (`sex`, `age`), scales odds to a 300–900 scorecard, computes EMI-based loan recommendations, generates exact SHAP explanations and adverse-action codes (`AA-01`–`AA-19`), and runs what-if simulations.
- A **dual-engine database layer** (`backend/database.py`) supporting SQLite (default, WAL mode) and PostgreSQL 16 (with optional `psycopg_pool` connection pooling).
- **Offline ML, Fairness Audit, Drift & Apache Spark pipelines** (`backend/ml/`) producing the model artifact, checksum sidecar, model card, fairness report, and Spark feature-parity report.

### Color Legend

| Color | Layer |
|---|---|
| Blue (`#eff6ff` / `#2563eb`) | Client / User Portals |
| Indigo (`#eef2ff` / `#4f46e5`) | Application / Flask API & Auth |
| Teal (`#f0fdfa` / `#0d9488`) | ML Inference, Scorecard, XAI & Drift |
| Amber (`#fffbeb` / `#d97706`) | Data Stores & Artifacts |
| Purple (`#f5f3ff` / `#7c3aed`) | Offline Batch ML / Fairness / Spark |
| Emerald (`#ecfdf5` / `#059669`) | External Systems |
| Slate (`#f8fafc` / `#475569`) | Infrastructure / CI/CD |

---

## 1. System Context Diagram

Shows the human actors, the CreditLens platform boundary, external services, and offline governance workflows.

```mermaid
flowchart LR
    classDef client fill:#eff6ff,stroke:#2563eb,stroke-width:1.5px,color:#1e3a8a
    classDef app fill:#eef2ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
    classDef external fill:#ecfdf5,stroke:#059669,stroke-width:1.5px,color:#065f46
    classDef offline fill:#f5f3ff,stroke:#7c3aed,stroke-width:1.5px,color:#4c1d95
    classDef data fill:#fffbeb,stroke:#d97706,stroke-width:1.5px,color:#92400e

    Officer["Loan Officer / Analyst (employee)"]:::client
    Checker["Reviewing Officer (employee checker)"]:::client
    Customer["Loan Applicant (customer)"]:::client
    Operator["ML Engineer / Operator (CLI)"]:::offline

    Platform["CreditLens Platform (React SPA + Flask API + Scoring Engine)"]:::app
    DB["SQLite / PostgreSQL 16 (Assumed prod DB: PostgreSQL)"]:::data
    SMTP["External SMTP Server (TLS port 587)"]:::external

    Officer -- "HTTPS: assess, history, reports, export" --> Platform
    Checker -- "HTTPS: manual review override" --> Platform
    Customer -- "HTTPS: private self-check (stateless)" --> Platform
    Operator -- "CLI: train, fairness, Spark, manage.py" --> Platform
    Platform -- "SQL read/write" --> DB
    Platform -- "SMTP STARTTLS: stored report email" --> SMTP
```

**Explanation:** Employees and customers interact exclusively through the React SPA over HTTPS. Employees run persisted assessments, submit maker-checker reviews (enforced so `reviewer_id != assessed_by`), view audit/drift/fairness reports, and export CSVs. Customers run private self-assessments that never write to the database. Operators run CLI utilities (`manage.py`) and offline training/fairness/Spark jobs.

---

## 2. Component Architecture Diagram

Maps the major code modules by layer and shows how runtime requests and offline artifacts connect.

```mermaid
flowchart TB
    classDef client fill:#eff6ff,stroke:#2563eb,stroke-width:1.5px,color:#1e3a8a
    classDef app fill:#eef2ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
    classDef ml fill:#f0fdfa,stroke:#0d9488,stroke-width:1.5px,color:#115e59
    classDef data fill:#fffbeb,stroke:#d97706,stroke-width:1.5px,color:#92400e
    classDef offline fill:#f5f3ff,stroke:#7c3aed,stroke-width:1.5px,color:#4c1d95
    classDef external fill:#ecfdf5,stroke:#059669,stroke-width:1.5px,color:#065f46

    subgraph ClientLayer["Client Layer (frontend/src)"]
        SPA["React 19 SPA (App.jsx, RequireRole.jsx)"]:::client
        ApiClient["API Client (api.js — fetch, Bearer token)"]:::client
        SPA --> ApiClient
    end

    subgraph AppLayer["Application Layer (backend/)"]
        FlaskAPI["Flask App Factory (app.py — /api/* routes, probes)"]:::app
        AuthSec["Security (security.py — scrypt, tokens, LRU throttle)"]:::app
        Schemas["Validation (schemas.py)"]:::app
        Repo["Repository (repository.py — SQL & audit_logs)"]:::app
        Obs["Observability (observability.py — JSON logs)"]:::app
        Outbox["Email Outbox (outbox.py, mailer.py)"]:::app
        FlaskAPI --> AuthSec
        FlaskAPI --> Schemas
        FlaskAPI --> Repo
        FlaskAPI --> Obs
        FlaskAPI --> Outbox
    end

    subgraph MLLayer["Scoring, XAI & Monitoring Layer"]
        ModelSvc["ModelService (scoring.py — SHA-256 check)"]:::ml
        Feat["Features (ml/features.py — no sex/age)"]:::ml
        Card["Scorecard & Adverse Action (ml/scorecard.py, ml/adverse_action.py)"]:::ml
        XAI["SHAP & Plain Text (ml/explain.py, explanations.py)"]:::ml
        Drift["PSI Drift Monitor (ml/drift.py)"]:::ml
        ModelSvc --> Feat
        ModelSvc --> Card
        ModelSvc --> XAI
        FlaskAPI --> Drift
    end

    subgraph DataLayer["Data & Artifacts Layer"]
        DB["Database (database.py — users, customers, assessments, audit_logs, manual_reviews, email_outbox)"]:::data
        Artifact["Model Artifact & Checksum (models/credit_risk_model.pkl + .sha256)"]:::data
        Reports["Audit Reports (reports/*.json, *.md, *.csv)"]:::data
    end

    subgraph OfflineLayer["Offline ML & Spark Layer (backend/ml/)"]
        Pipelines["Batch Jobs (train.py, fairness.py, spark_pipeline.py)"]:::offline
    end

    SMTP["SMTP Mail Server"]:::external

    ApiClient -- "HTTPS JSON + Bearer + Idempotency-Key" --> FlaskAPI
    FlaskAPI -- "In-process assess()" --> ModelSvc
    Repo -- "SQL (? / %s)" --> DB
    Outbox -- "SMTP STARTTLS" --> SMTP
    Artifact -. "Verified load at startup" .-> ModelSvc
    Reports -. "Read by /api/report & /api/monitoring/drift" .-> FlaskAPI
    Pipelines -. "Writes model, checksum & reports" .-> Artifact
    Pipelines -. "Writes JSON/MD/CSV reports" .-> Reports
```

**Explanation:** `app.py` orchestrates authentication (`security.py`), validation (`schemas.py`), scoring (`scoring.py`), persistence (`repository.py`), audit trails, and optional email queuing (`outbox.py`). The model artifact is verified via SHA-256 checksum on startup before `joblib.load()`. Offline training, fairness auditing, and Apache Spark parity checks write versioned artifacts and reports consumed read-only by the API.

---

## 3. Data Flow Diagram (Primary Request Sequence)

Traces the core employee loan assessment lifecycle: `POST /api/assessments`, optional maker-checker review, and optional queued email delivery.

```mermaid
sequenceDiagram
    autonumber
    actor Officer as Loan Officer (SPA)
    participant API as Flask API (app.py)
    participant Sec as Auth & Validation
    participant ML as ModelService + SHAP
    participant DB as SQLite / PostgreSQL
    participant Mail as Outbox / SMTP

    Officer->>API: POST /api/assessments (Bearer token, Idempotency-Key, 22 inputs)
    API->>Sec: Attach X-Request-ID, verify token_version & employee role, validate inputs
    Sec-->>API: Clean validated payload

    API->>DB: Lookup Idempotency-Key (if header provided)
    alt Existing key found
        DB-->>API: Return stored assessment row
        API-->>Officer: 200 OK (X-Idempotent-Replay: true)
    else New assessment
        API->>ML: ModelService.assess(clean)
        ML-->>API: Score (300-900), PD, risk band, action, SHAP reasons, AA codes, what-if
        API->>DB: save_assessment() + record_audit(ASSESSMENT_CREATED)
        DB-->>API: assessment_id
        API-->>Officer: 201 Created (full assessment JSON)
    end

    opt Maker-Checker Review (different employee)
        Officer->>API: POST /api/assessments/{id}/review
        API->>DB: Verify reviewer != assessed_by, insert manual_reviews + audit log
        DB-->>API: review record
        API-->>Officer: 201 Created
    end

    opt Asynchronous Email Notification
        Officer->>API: POST /api/assessments/{id}/email/queue
        API->>DB: Insert email_outbox (status=pending) + audit log
        API-->>Officer: 202 Accepted (outbox_id)
        Mail->>DB: manage.py process-outbox polls pending rows
        Mail->>Mail: SMTP STARTTLS send_assessment_email()
        Mail->>DB: Update status=sent / failed + audit log
    end
```

**Explanation:** Customer self-checks (`POST /api/self-assessment`) reuse `ModelService.assess(clean)` identically but skip `Idempotency-Key` checks and perform no database writes. Password changes (`POST /api/auth/password`) increment `users.token_version`, revoking all previously issued tokens while returning a refreshed token for the active session.

---

## 4. Deployment Diagram

Grounded directly in `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, and `.github/workflows/ci.yml`.

```mermaid
flowchart LR
    classDef client fill:#eff6ff,stroke:#2563eb,stroke-width:1.5px,color:#1e3a8a
    classDef infra fill:#f8fafc,stroke:#475569,stroke-width:1.5px,color:#0f172a
    classDef app fill:#eef2ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
    classDef data fill:#fffbeb,stroke:#d97706,stroke-width:1.5px,color:#92400e
    classDef external fill:#ecfdf5,stroke:#059669,stroke-width:1.5px,color:#065f46

    Browser["User Browser"]:::client

    subgraph Compose["Docker Compose Stack (docker-compose.yml)"]
        Nginx["frontend container (nginx:1.27-alpine, :8080 -> :80, SPA + /api proxy)"]:::infra
        Backend["backend container (python:3.12-slim, gunicorn 2w x 4t, :5000, non-root)"]:::app
        Postgres["db container (postgres:16, :5432, healthcheck pg_isready)"]:::data
        Vol["Volume: pgdata"]:::data
        Postgres --- Vol
    end

    CI["GitHub Actions (.github/workflows/ci.yml): sha256sum, pytest, eslint, vite build"]:::infra
    SMTP["External SMTP Server (:587 STARTTLS)"]:::external

    Browser -- "HTTP :8080" --> Nginx
    Nginx -- "Reverse proxy /api/* -> :5000" --> Backend
    Backend -- "PostgreSQL (psycopg / psycopg-pool)" --> Postgres
    Backend -- "SMTP STARTTLS (optional)" --> SMTP
    CI -. "Validates PRs & pushes to main" .-> Compose
```

**Explanation:** In Docker Compose, the Nginx frontend container serves static Vite build assets (built with `VITE_API_URL=""` for same-origin requests) and reverse-proxies `/api/*` to the Flask/Gunicorn backend container. The backend waits for PostgreSQL health (`pg_isready`), enforces `APP_ENV=production` fail-closed checks and `REQUIRE_MODEL_CHECKSUM=true`, logs JSON with `request_id`, and exposes `/api/live` and `/api/ready` probes. The email outbox worker (`python manage.py process-outbox`) is invoked manually or via external scheduler (no dedicated worker container is configured in `docker-compose.yml` yet).

---

## Component Table

| Component | Responsibility | Source Path |
|---|---|---|
| React SPA & Routing | Public, Employee, and Customer portals with `HashRouter` | `frontend/src/App.jsx` |
| Role Guard | Redirects unauthenticated or wrong-role users | `frontend/src/RequireRole.jsx` |
| API Client | `fetch` wrapper, Bearer token, `??` base URL handling, CSV download | `frontend/src/api.js` |
| Flask API & Routes | App factory, `/api/*` endpoints, CORS, security headers, `ProxyFix`, probes | `backend/app.py` |
| Config & Production Checks | Env vars, fail-closed `APP_ENV=production` validation, pool/checksum settings | `backend/config.py` |
| Security & Auth | `scrypt` hashing, legacy SHA-256 upgrade, `token_version` revocation, bounded LRU login throttle, `file_sha256` | `backend/security.py` |
| Input Validation | Field type/range/regex checks and cross-field rules (`employment_years <= age - 14`) | `backend/schemas.py` |
| Database Layer | Dual SQLite/PostgreSQL engine, optional `psycopg_pool`, schema init & additive column migrations | `backend/database.py` |
| Repository | Customer upsert, assessment insert (idempotent), `audit_logs` writer | `backend/repository.py` |
| Structured Logging | Zero-dependency JSON/text formatter with `request_id` injection | `backend/observability.py` |
| Scoring Service | SHA-256 verified model load, `assess()`, `what_if`, adverse-action codes | `backend/scoring.py` |
| Feature Engineering | 22 raw + 9 engineered features (excludes `sex`, `age`), vectorized `compute_emi_series` | `backend/ml/features.py` |
| Scorecard & Affordability | 300–900 odds scaling (`BASE_SCORE=600`, `PDO=50`), risk bands, EMI recommendation | `backend/ml/scorecard.py` |
| Adverse-Action Codes | Standardized `AA-01`–`AA-19` reason codes from SHAP `increases_risk` factors | `backend/ml/adverse_action.py` |
| SHAP Explainability | Exact `LinearExplainer` / `TreeExplainer`, grouped additive log-odds | `backend/ml/explain.py` |
| Plain-Language Copy | Applicant-specific reasons and improvement tips aligned to SHAP direction | `backend/explanations.py` |
| Drift Monitor | PSI score-drift calculation vs. `test_predictions.csv` baseline | `backend/ml/drift.py` |
| Email Mailer & Outbox | Plain-text/HTML SMTP sender plus retryable DB outbox processor | `backend/mailer.py`, `backend/outbox.py` |
| Admin CLI | `create-employee`, `reset-password`, `list-users`, `seed-demo`, `process-outbox` | `backend/manage.py` |
| Offline Training & Reports | 5-model CV comparison, 1-SE selection, model card, plots | `backend/ml/train.py`, `backend/ml/metrics.py`, `backend/ml/plots.py`, `backend/ml/model_card.py` |
| Fairness Audit | Demographic parity + 95% bootstrap CI gate, 4/5ths DI, equalized odds, proxy test | `backend/ml/fairness.py` |
| Spark Pipeline | PySpark data quality, feature parity verification, MLlib LR cross-check, Parquet export | `backend/ml/spark_pipeline.py` |
| Container & CI Config | Multi-stage Dockerfiles, Nginx proxy, Compose stack, GitHub Actions CI | `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `.github/workflows/ci.yml` |
| Automated Tests | 79 pytest tests (auth, hardening, assessments, model, recommendations, Week 2 & 3) | `backend/tests/` |

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, React Router 7 (`HashRouter`), Vite 8, ESLint 10, CSS custom properties (dark/light theme) |
| **Backend API** | Python 3.12 (3.10+ supported), Flask 3, `flask-cors`, `itsdangerous`, Werkzeug (`scrypt`, `ProxyFix`), Gunicorn |
| **Data Storage** | SQLite (WAL mode, default) or PostgreSQL 16 (`psycopg[binary]`, optional `psycopg-pool`) |
| **Machine Learning** | scikit-learn (champion: Logistic Regression, test AUC `0.9679`), XGBoost, LightGBM, SHAP, pandas, NumPy, joblib |
| **Big Data / Batch** | Apache Spark (`pyspark`, optional — Spark MLlib LR AUC `0.9678`, feature parity `< 1.8e-15`) |
| **Email** | Python `smtplib` (STARTTLS, port 587) with DB-backed outbox queue |
| **DevOps & CI** | Docker multi-stage builds, Nginx 1.27, Docker Compose, GitHub Actions (`sha256sum`, `pytest`, `eslint`, `vite build`) |

---

## Assumptions and Open Questions

- **Assumed — Production Database:** `docker-compose.yml` configures PostgreSQL 16 as the containerized database, while local dev defaults to SQLite. Exact production hosting (managed RDS/Cloud SQL vs. self-hosted) is not defined in the repo.
- **Assumed — TLS Termination:** `frontend/nginx.conf` listens on plain HTTP port 80 (mapped to host `8080`). Production HTTPS/TLS termination is assumed to sit upstream at a reverse proxy, ingress controller, or load balancer (`TRUST_PROXY_COUNT=1`).
- **Assumed — Outbox Worker Scheduling:** `python manage.py process-outbox` exists, but no cron job, Kubernetes CronJob, or dedicated worker container is configured in `docker-compose.yml`. Confirm how scheduled outbox processing should be deployed.
- **Assumed — Multi-Worker Rate Limiting:** The in-memory LRU login throttle in `backend/security.py` is per-process. With Gunicorn running `--workers 2`, effective limit per client is up to 2x `LOGIN_MAX_ATTEMPTS`. Open question: should Redis be added for shared rate limiting?
- **Open Question — EMI Feature Alignment:** `ml/features.py` defaults `compute_emi_series(..., annual_rate=0.0)` to preserve parity with the shipped model (`v2026.09.21-f67b27`, trained on scikit-learn `1.8.0`), whereas `ml/scorecard.py` uses `11%` reducing-balance interest (`ASSUMED_ANNUAL_RATE = 0.11`). Confirm when to retrain the model and align `ml/spark_pipeline.py` to `0.11`.
- **Open Question — Legacy Naming:** The product is named **CreditLens**, while several internal identifiers retain the earlier name `creditguard` (`creditguard.db`, logger name, token salt `creditguard-auth`, Postgres DB name, dataset filename). Confirm whether to keep for backwards compatibility or rename in a dedicated migration.
- **Open Question — Synthetic Data Calibration:** The dataset has a balanced 50/50 target split. Before real lending use, prior-odds recalibration, formal schema migrations (Alembic), and data retention/erasure workflows (GDPR/DPDP) are required.
