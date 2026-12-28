import numpy as np
import pytest

from database import open_db
from ml.drift import calculate_psi, evaluate_score_drift, psi_status
from outbox import process_outbox
from tests.conftest import BAD_CUSTOMER, GOOD_CUSTOMER, auth, login, register


def test_adverse_action_codes_attached_only_to_non_approved(client, employee_token):
    good = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token)).get_json()
    bad = client.post("/api/assessments", json=BAD_CUSTOMER, headers=auth(employee_token)).get_json()
    assert good["adverse_action_codes"] == []
    assert bad["adverse_action_codes"]
    assert all(c["code"].startswith("AA-") for c in bad["adverse_action_codes"])


def test_maker_checker_manual_review_workflow(client, employee_token):
    # Create second employee (checker)
    assert register(client, role="employee", username="checker1", employee_id="EMP002", invite_code="BANK-2026").status_code == 201
    checker_token = login(client, role="employee", username="checker1", employee_id="EMP002").get_json()["token"]

    created = client.post("/api/assessments", json=BAD_CUSTOMER, headers=auth(employee_token)).get_json()
    aid = created["id"]

    # Maker cannot review their own assessment.
    self_rev = client.post(
        f"/api/assessments/{aid}/review",
        json={"decision": "decline", "reason": "Confirmed high default risk after verification."},
        headers=auth(employee_token),
    )
    assert self_rev.status_code == 403

    # Short justification rejected.
    bad_rev = client.post(
        f"/api/assessments/{aid}/review",
        json={"decision": "decline", "reason": "no"},
        headers=auth(checker_token),
    )
    assert bad_rev.status_code == 400

    # Checker succeeds.
    ok_rev = client.post(
        f"/api/assessments/{aid}/review",
        json={"decision": "approve_reduced", "approved_amount": 150000, "reason": "Verified collateral reduces exposure sufficiently."},
        headers=auth(checker_token),
    )
    assert ok_rev.status_code == 201
    detail = client.get(f"/api/assessments/{aid}", headers=auth(checker_token)).get_json()["assessment"]
    assert detail["manual_review"]["decision"] == "approve_reduced"
    assert detail["manual_review"]["approved_amount"] == 150000

    # Duplicate review returns 409.
    dup = client.post(
        f"/api/assessments/{aid}/review",
        json={"decision": "decline", "reason": "Attempted duplicate manual override decision."},
        headers=auth(checker_token),
    )
    assert dup.status_code == 409


def test_email_outbox_queue_and_delivery(app, client, employee_token):
    aid = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token)).get_json()["id"]
    queued = client.post(f"/api/assessments/{aid}/email/queue", headers=auth(employee_token))
    assert queued.status_code == 202 and queued.get_json()["status"] == "pending"

    sent_calls = []

    def fake_sender(cfg, name, email, result):
        sent_calls.append((name, email, result["credit_score"]))

    stats = process_outbox(app.config, sender=fake_sender)
    assert stats == {"processed": 1, "sent": 1, "failed": 0, "requeued": 0}
    assert len(sent_calls) == 1 and sent_calls[0][1] == "asha@example.com"

    # Second run finds nothing pending.
    assert process_outbox(app.config, sender=fake_sender)["processed"] == 0

    with open_db(app.config) as conn:
        row = conn.execute("SELECT status, sent_at FROM email_outbox WHERE id = ?", (queued.get_json()["outbox_id"],)).fetchone()
        assert row["status"] == "sent" and row["sent_at"] is not None


def test_email_outbox_marks_failed_after_max_attempts(app, client, employee_token):
    aid = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token)).get_json()["id"]
    oid = client.post(f"/api/assessments/{aid}/email/queue", headers=auth(employee_token)).get_json()["outbox_id"]

    def failing_sender(cfg, name, email, result):
        raise RuntimeError("SMTP unreachable")

    assert process_outbox(app.config, max_attempts=2, sender=failing_sender)["requeued"] == 1
    assert process_outbox(app.config, max_attempts=2, sender=failing_sender)["failed"] == 1

    with open_db(app.config) as conn:
        row = conn.execute("SELECT status, attempts FROM email_outbox WHERE id = ?", (oid,)).fetchone()
        assert row["status"] == "failed" and row["attempts"] == 2


def test_cursor_pagination_walks_assessments_without_overlap(client, employee_token):
    ids = []
    for i in range(5):
        payload = {**GOOD_CUSTOMER, "customerEmail": f"c{i}@example.com"}
        ids.append(client.post("/api/assessments", json=payload, headers=auth(employee_token)).get_json()["id"])

    seen = []
    cursor = None
    while True:
        url = "/api/assessments?limit=2" + (f"&cursor={cursor}" if cursor else "")
        body = client.get(url, headers=auth(employee_token)).get_json()
        seen.extend([row["id"] for row in body["assessments"]])
        cursor = body["next_cursor"]
        if not cursor:
            break
    assert len(seen) == 5 and len(set(seen)) == 5 and set(seen) == set(ids)


def test_psi_drift_calculation_and_endpoint(client, employee_token):
    rng = np.random.default_rng(0)
    base = rng.normal(620, 80, 1000)
    same = rng.normal(620, 80, 500)
    shifted = rng.normal(480, 70, 500)

    assert psi_status(calculate_psi(base, same)) == "stable"
    assert psi_status(calculate_psi(base, shifted)) == "significant_shift"

    res = evaluate_score_drift(base.tolist(), [600] * 5)
    assert res["status"] == "insufficient_data"

    api_res = client.get("/api/monitoring/drift", headers=auth(employee_token))
    assert api_res.status_code == 200
    assert api_res.get_json()["drift"]["status"] == "insufficient_data"
