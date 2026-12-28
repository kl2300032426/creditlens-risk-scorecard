"""Transactional email outbox processor for non-blocking, retryable delivery."""

from __future__ import annotations

import json
import logging

from database import open_db
from mailer import MailNotConfigured, send_assessment_email
from repository import record_audit

log = logging.getLogger("creditguard")


def enqueue_assessment_email(conn, assessment_id: int, recipient_email: str) -> int:
    """Insert a pending outbox item inside the caller's DB transaction."""
    row = conn.execute(
        """INSERT INTO email_outbox (assessment_id, recipient_email, status, attempts)
           VALUES (?, ?, 'pending', 0) RETURNING id""",
        (assessment_id, recipient_email),
    ).fetchone()
    return int(row["id"])


def process_outbox(cfg, limit: int = 25, max_attempts: int = 3, sender=send_assessment_email) -> dict:
    """Deliver pending outbox emails with retry tracking."""
    stats = {"processed": 0, "sent": 0, "failed": 0, "requeued": 0}
    with open_db(cfg) as conn:
        pending = conn.execute(
            """SELECT o.id, o.assessment_id, o.recipient_email, o.attempts,
                      a.result_json, c.name AS customer_name
               FROM email_outbox o
               JOIN assessments a ON a.id = o.assessment_id
               JOIN customers c ON c.id = a.customer_id
               WHERE o.status = 'pending' AND o.attempts < ?
               ORDER BY o.id ASC LIMIT ?""",
            (max_attempts, limit),
        ).fetchall()

    for row in pending:
        stats["processed"] += 1
        attempts = int(row["attempts"] or 0) + 1
        try:
            sender(cfg, row["customer_name"], row["recipient_email"], json.loads(row["result_json"]))
        except MailNotConfigured as exc:
            with open_db(cfg) as conn:
                conn.execute(
                    "UPDATE email_outbox SET attempts = ?, status = 'pending', last_error = ? WHERE id = ?",
                    (attempts - 1, str(exc)[:300], row["id"]),
                )
            stats["requeued"] += 1
            break
        except Exception as exc:
            log.exception("Outbox delivery failed for id=%s (attempt %s)", row["id"], attempts)
            new_status = "failed" if attempts >= max_attempts else "pending"
            with open_db(cfg) as conn:
                conn.execute(
                    "UPDATE email_outbox SET attempts = ?, status = ?, last_error = ? WHERE id = ?",
                    (attempts, new_status, str(exc)[:300], row["id"]),
                )
                if new_status == "failed":
                    record_audit(
                        conn,
                        action="ASSESSMENT_EMAIL_FAILED",
                        resource_type="assessment",
                        resource_id=row["assessment_id"],
                        metadata={"outbox_id": row["id"], "attempts": attempts},
                    )
            if new_status == "failed":
                stats["failed"] += 1
            else:
                stats["requeued"] += 1
        else:
            with open_db(cfg) as conn:
                conn.execute(
                    "UPDATE email_outbox SET attempts = ?, status = 'sent', last_error = NULL, "
                    "sent_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (attempts, row["id"]),
                )
                conn.execute(
                    "UPDATE assessments SET email_sent_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (row["assessment_id"],),
                )
                record_audit(
                    conn,
                    action="ASSESSMENT_EMAIL_SENT",
                    resource_type="assessment",
                    resource_id=row["assessment_id"],
                    metadata={"outbox_id": row["id"], "via": "outbox"},
                )
            stats["sent"] += 1
    return stats
