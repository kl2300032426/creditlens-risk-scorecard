"""Saving assessments. Used by the API and by manage.py (demo data)."""

from __future__ import annotations

import json


def save_assessment(conn, *, name, email, assessed_by, clean, result, model_name, model_version,
                    created_at=None) -> int:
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
               "model_name", "model_version", "result_json"]
    values = [customer_id, assessed_by, *clean.values(),
              result["decision"], result["risk_label"], result["risk_band"],
              result["recommendation"]["action"], result["credit_score"],
              result["probability_of_default"], result["good_credit_probability"],
              result["poor_credit_probability"], model_name, model_version, json.dumps(result)]
    if created_at:
        columns.append("created_at")
        values.append(created_at)

    return conn.execute(
        f"INSERT INTO assessments ({', '.join(columns)}) "
        f"VALUES ({', '.join('?' * len(columns))}) RETURNING id", values
    ).fetchone()["id"]
