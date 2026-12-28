import json
import logging

from database import open_db
from observability import JsonFormatter
from tests.conftest import GOOD_CUSTOMER, auth


def test_liveness_and_readiness_probes(client):
    live = client.get("/api/live")
    assert live.status_code == 200 and live.get_json()["status"] == "alive"
    ready = client.get("/api/ready")
    assert ready.status_code == 200
    body = ready.get_json()
    assert body["status"] == "ready" and body["db"] == "up" and body["model"]


def test_idempotency_key_prevents_duplicate_assessments(client, employee_token):
    headers = {**auth(employee_token), "Idempotency-Key": "req-idem-001"}
    r1 = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=headers)
    assert r1.status_code == 201
    assert "X-Idempotent-Replay" not in r1.headers

    r2 = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=headers)
    assert r2.status_code == 200
    assert r2.headers.get("X-Idempotent-Replay") == "true"
    assert r2.get_json()["id"] == r1.get_json()["id"]

    # Confirm only 1 row was stored in assessments.
    listing = client.get("/api/assessments", headers=auth(employee_token)).get_json()
    assert listing["total"] == 1


def test_invalid_idempotency_key_rejected(client, employee_token):
    headers = {**auth(employee_token), "Idempotency-Key": "bad key with spaces"}
    r = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=headers)
    assert r.status_code == 400


def test_audit_logs_capture_actions_and_are_employee_only(client, employee_token, customer_token):
    assert client.get("/api/audit-logs").status_code == 401
    assert client.get("/api/audit-logs", headers=auth(customer_token)).status_code == 403

    created = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token))
    assert created.status_code == 201
    aid = created.get_json()["id"]
    assert client.get(f"/api/assessments/{aid}", headers=auth(employee_token)).status_code == 200
    assert client.get("/api/assessments/export.csv", headers=auth(employee_token)).status_code == 200

    res = client.get("/api/audit-logs", headers=auth(employee_token)).get_json()
    actions = {item["action"] for item in res["logs"]}
    assert {"SIGNUP", "LOGIN_SUCCESS", "ASSESSMENT_CREATED", "ASSESSMENT_VIEWED", "ASSESSMENT_EXPORTED"} <= actions

    filtered = client.get("/api/audit-logs?action=ASSESSMENT_CREATED", headers=auth(employee_token)).get_json()
    assert filtered["total"] == 1 and filtered["logs"][0]["resource_id"] == aid


def test_json_log_formatter_includes_request_id(app):
    formatter = JsonFormatter()
    with app.test_request_context("/api/health", headers={"X-Request-ID": "req-log-42"}):
        app.preprocess_request()
        record = logging.LogRecord("test", logging.INFO, __file__, 1, "hello %s", ("world",), None)
        data = json.loads(formatter.format(record))
        assert data["level"] == "INFO"
        assert data["message"] == "hello world"
        assert data["request_id"] == "req-log-42"
