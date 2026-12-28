"""Saving assessments. Used by the API and by manage.py (demo data)."""

from __future__ import annotations

import json


def save_assessment(conn, *, name, email, assessed_by, clean, result, model_name, model_version,
                    created_at=None, idempotency_key=None) -> int:
    """Insert (or update) the customer and add one assessment. Returns the assessment id."""
    customer_id = conn.execute(
        """INSERT INTO customers (name, email) VALUES (?, ?)
           ON CONFLICT(email) DO UPDATE SET name = excluded.name
           RETURNING id""",
        (name, email),
    ).fetchone()["id"]

    columns = ["customer_id", "assessed_by", *clean.keys(),
               "decision", "risk_label", "risk_band", "recommendation", "risk_score",
               "probability_of_default", "good_credit_probability", "poor_credit_probability",
               "model_name", "model_version", "result_json", "idempotency_key"]
    values = [customer_id, assessed_by, *clean.values(),
              result["decision"], result["risk_label"], result["risk_band"],
              result["recommendation"]["action"], result["credit_score"],
              result["probability_of_default"], result["good_credit_probability"],
              result["poor_credit_probability"], model_name, model_version, json.dumps(result),
              idempotency_key]
    if created_at:
        columns.append("created_at")
        values.append(created_at)

    return conn.execute(
        f"INSERT INTO assessments ({', '.join(columns)}) "
        f"VALUES ({', '.join('?' * len(columns))}) RETURNING id", values
    ).fetchone()["id"]


def find_assessment_by_idempotency_key(conn, key: str):
    """Look up an existing assessment row created with the same Idempotency-Key."""
    return conn.execute(
        """SELECT a.id, a.result_json, c.name AS customer_name, c.email AS customer_email
           FROM assessments a JOIN customers c ON c.id = a.customer_id
           WHERE a.idempotency_key = ?""",
        (key,),
    ).fetchone()


def record_audit(conn, *, action: str, user_id=None, resource_type=None, resource_id=None,
                 request_id=None, ip_address=None, metadata: dict | None = None) -> None:
    """Append an immutable audit-log event inside the current DB transaction."""
    conn.execute(
        """INSERT INTO audit_logs
           (user_id, action, resource_type, resource_id, request_id, ip_address, metadata_json)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            action,
            resource_type,
            resource_id,
            request_id,
            ip_address,
            json.dumps(metadata) if metadata is not None else None,
        ),
    )
