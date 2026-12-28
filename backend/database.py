"""
Database access for SQLite (default) and PostgreSQL.

Set DATABASE_URL=postgresql://user:password@host:5432/creditguard to use PostgreSQL.
All SQL in the app is written once with ``?`` placeholders and translated here.
"""

from __future__ import annotations

import atexit
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

try:  # PostgreSQL support is optional
    import psycopg
    from psycopg.rows import dict_row

    _PG_INTEGRITY = (psycopg.IntegrityError,)
except ImportError:  # pragma: no cover
    psycopg = None
    _PG_INTEGRITY = ()

try:  # Optional connection pooling for PostgreSQL under concurrency
    from psycopg_pool import ConnectionPool
except ImportError:  # pragma: no cover
    ConnectionPool = None

_pg_pools: dict[tuple[str, int, int], object] = {}
_pg_pools_lock = threading.Lock()

IntegrityError = (sqlite3.IntegrityError, *_PG_INTEGRITY)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            {pk},
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT NOT NULL,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('customer', 'employee')),
    employee_id   TEXT UNIQUE,
    token_version INTEGER NOT NULL DEFAULT 1,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS customers (
    id         {pk},
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS assessments (
    id                      {pk},
    customer_id             INTEGER NOT NULL REFERENCES customers(id),
    assessed_by             INTEGER REFERENCES users(id),
    age                     INTEGER,
    sex                     TEXT,
    employment_type         TEXT,
    employment_years        {real},
    monthly_income          {real},
    cibil_score             INTEGER,
    past_loans              INTEGER,
    on_time_payments        INTEGER,
    late_payments           INTEGER,
    defaults                INTEGER,
    existing_loans          INTEGER,
    existing_emi            {real},
    credit_utilization      {real},
    dti_ratio               {real},
    bank_balance            {real},
    savings_balance         {real},
    new_loan_amount         {real},
    loan_duration_months    INTEGER,
    loan_purpose            TEXT,
    identity_verified       INTEGER,
    address_verified        INTEGER,
    employment_verified     INTEGER,
    background_verified     INTEGER,
    collateral_available    INTEGER,
    decision                TEXT,
    risk_label              TEXT,
    risk_band               TEXT,
    recommendation          TEXT,
    risk_score              INTEGER,
    probability_of_default  {real},
    good_credit_probability {real},
    poor_credit_probability {real},
    model_name              TEXT,
    model_version           TEXT,
    result_json             TEXT,
    idempotency_key         TEXT,
    email_sent_at           TIMESTAMP,
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id            {pk},
    user_id       INTEGER REFERENCES users(id),
    action        TEXT NOT NULL,
    resource_type TEXT,
    resource_id   INTEGER,
    request_id    TEXT,
    ip_address    TEXT,
    metadata_json TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS manual_reviews (
    id              {pk},
    assessment_id   INTEGER NOT NULL UNIQUE REFERENCES assessments(id),
    reviewer_id     INTEGER NOT NULL REFERENCES users(id),
    decision        TEXT NOT NULL CHECK (decision IN ('approve', 'approve_reduced', 'decline')),
    approved_amount {real},
    reason          TEXT NOT NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS email_outbox (
    id              {pk},
    assessment_id   INTEGER NOT NULL REFERENCES assessments(id),
    recipient_email TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('pending', 'sent', 'failed')),
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_error      TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sent_at         TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_assessments_created  ON assessments(created_at);
CREATE INDEX IF NOT EXISTS idx_assessments_customer ON assessments(customer_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created   ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action    ON audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_email_outbox_status  ON email_outbox(status, id);
"""

# Columns added after the first release, so an older database is upgraded in place.
NEW_ASSESSMENT_COLUMNS = {
    "assessed_by": "INTEGER",
    "risk_band": "TEXT",
    "recommendation": "TEXT",
    "probability_of_default": "DOUBLE PRECISION",
    "model_name": "TEXT",
    "model_version": "TEXT",
    "result_json": "TEXT",
    "idempotency_key": "TEXT",
    "email_sent_at": "TIMESTAMP",
}
NEW_USER_COLUMNS = {
    "token_version": "INTEGER NOT NULL DEFAULT 1",
}


def uses_postgres(cfg) -> bool:
    return str(cfg.get("DATABASE_URL", "")).startswith(("postgres://", "postgresql://"))


def _get_pg_pool(cfg):
    if ConnectionPool is None:
        return None
    dsn = cfg["DATABASE_URL"]
    min_size = max(int(cfg.get("DB_POOL_MIN", 1)), 1)
    max_size = max(int(cfg.get("DB_POOL_MAX", 10)), min_size)
    key = (dsn, min_size, max_size)
    with _pg_pools_lock:
        pool = _pg_pools.get(key)
        if pool is None:
            pool = ConnectionPool(
                conninfo=dsn,
                min_size=min_size,
                max_size=max_size,
                kwargs={"row_factory": dict_row},
            )
            _pg_pools[key] = pool
            atexit.register(pool.close)
        return pool


class Conn:
    """Small wrapper so the rest of the code does not care which database it is."""

    def __init__(self, raw, postgres: bool):
        self.raw, self.postgres = raw, postgres

    def execute(self, sql: str, params=()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.raw.execute(sql, params)


def _connect(cfg) -> Conn:
    if uses_postgres(cfg):
        if psycopg is None:
            raise RuntimeError("DATABASE_URL is set but psycopg is not installed: pip install 'psycopg[binary]'")
        raw = psycopg.connect(cfg["DATABASE_URL"], row_factory=dict_row)
        raw.execute("SET TIME ZONE 'UTC'")
        return Conn(raw, True)
    path = Path(cfg["DATABASE_PATH"])
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(path, timeout=10)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return Conn(raw, False)


@contextmanager
def open_db(cfg):
    """Commit on success, roll back on error, always return/close connection."""
    if uses_postgres(cfg):
        if psycopg is None:
            raise RuntimeError("DATABASE_URL is set but psycopg is not installed: pip install 'psycopg[binary]'")
        pool = _get_pg_pool(cfg)
        if pool is not None:
            with pool.connection() as raw:
                raw.execute("SET TIME ZONE 'UTC'")
                try:
                    yield Conn(raw, True)
                    raw.commit()
                except Exception:
                    raw.rollback()
                    raise
            return
    conn = _connect(cfg)
    try:
        yield conn
        conn.raw.commit()
    except Exception:
        conn.raw.rollback()
        raise
    finally:
        conn.raw.close()


def init_database(cfg) -> None:
    pg = uses_postgres(cfg)
    ddl = SCHEMA.format(
        pk="SERIAL PRIMARY KEY" if pg else "INTEGER PRIMARY KEY AUTOINCREMENT",
        real="DOUBLE PRECISION" if pg else "REAL",
    )
    with open_db(cfg) as conn:
        if not pg:
            conn.execute("PRAGMA journal_mode = WAL")
        for statement in ddl.split(";"):
            if statement.strip():
                conn.execute(statement)
        if pg:
            for column, kind in NEW_USER_COLUMNS.items():
                conn.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {kind}")
            for column, kind in NEW_ASSESSMENT_COLUMNS.items():
                conn.execute(f"ALTER TABLE assessments ADD COLUMN IF NOT EXISTS {column} {kind}")
        else:
            existing_users = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
            for column, kind in NEW_USER_COLUMNS.items():
                if column not in existing_users:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {column} {kind}")
            existing = {r["name"] for r in conn.execute("PRAGMA table_info(assessments)").fetchall()}
            for column, kind in NEW_ASSESSMENT_COLUMNS.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE assessments ADD COLUMN {column} {kind.replace('DOUBLE PRECISION', 'REAL')}")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_assessments_idempotency "
            "ON assessments(idempotency_key) WHERE idempotency_key IS NOT NULL"
        )


def iso_utc(value):
    """Timestamps as ISO-8601 UTC strings, whichever database produced them."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(microsecond=0).isoformat() + "Z"
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).replace(" ", "T")
    return text if text.endswith("Z") else text + "Z"


if __name__ == "__main__":
    from config import Config

    cfg = {"DATABASE_URL": Config.DATABASE_URL, "DATABASE_PATH": Config.DATABASE_PATH}
    init_database(cfg)
    print("Database ready:", "PostgreSQL" if uses_postgres(cfg) else Config.DATABASE_PATH)
