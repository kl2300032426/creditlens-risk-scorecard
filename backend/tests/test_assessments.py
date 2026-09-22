from unittest.mock import patch

from database import open_db
from tests.conftest import BAD_CUSTOMER, GOOD_CUSTOMER, MODERATE_CUSTOMER, auth


def post(client, token, payload, path="/api/assessments"):
    return client.post(path, json=payload, headers=auth(token))


def test_good_customer_is_approved_with_full_result(client, employee_token):
    r = post(client, employee_token, GOOD_CUSTOMER)
    body = r.get_json()
    assert r.status_code == 201 and body["success"]
    assert body["decision"] == "GOOD CREDIT" and body["risk_label"] == "LOWER RISK"
    assert 300 <= body["credit_score"] <= 900
    assert abs(body["good_credit_probability"] + body["probability_of_default"] - 100) < 0.05
    assert body["explanation"] and body["improvement_advice"] and body["model"]["name"]
    first = body["explanation"][0]
    assert {"feature", "impact", "direction", "reason"} <= first.keys()


def test_bad_customer_is_rejected_with_advice(client, employee_token):
    body = post(client, employee_token, BAD_CUSTOMER).get_json()
    assert body["decision"] == "POOR CREDIT"
    assert body["risk_band"] in ("High", "Very High")
    assert len(body["improvement_advice"]) >= 2


def test_what_if_suggestions_are_real_improvements(client, employee_token):
    body = post(client, employee_token, MODERATE_CUSTOMER).get_json()
    assert body["what_if"], "a mid-risk customer should get what-if suggestions"
    for item in body["what_if"]:
        assert item["new_score"] >= body["credit_score"] + 5
        assert item["score_gain"] == item["new_score"] - body["credit_score"]


def test_explanations_agree_with_shap_direction(client, employee_token):
    """A factor the model penalises must never be described as 'healthy'."""
    body = post(client, employee_token, BAD_CUSTOMER).get_json()
    for item in body["explanation"]:
        if item["direction"] == "increases_risk":
            assert "healthy" not in item["reason"].lower()


def test_score_moves_the_right_way(client, employee_token):
    good = post(client, employee_token, GOOD_CUSTOMER).get_json()["credit_score"]
    bad = post(client, employee_token, BAD_CUSTOMER).get_json()["credit_score"]
    assert good > bad + 100


def test_more_late_payments_never_raises_the_score(client, employee_token):
    scores = [
        post(client, employee_token, {**GOOD_CUSTOMER, "late_payments": n}).get_json()["credit_score"]
        for n in (0, 3, 8, 15)
    ]
    assert scores == sorted(scores, reverse=True)


def test_sex_and_age_do_not_change_the_score(client, employee_token):
    base = post(client, employee_token, GOOD_CUSTOMER).get_json()["credit_score"]
    other = post(client, employee_token, {**GOOD_CUSTOMER, "sex": "male", "age": 58}).get_json()["credit_score"]
    assert base == other


def test_assessment_is_stored_and_listed(client, employee_token, app):
    post(client, employee_token, GOOD_CUSTOMER)
    post(client, employee_token, GOOD_CUSTOMER)  # same customer again
    r = client.get("/api/assessments", headers=auth(employee_token)).get_json()
    assert r["total"] == 2 and r["assessments"][0]["assessed_by"] == "Test User"
    with open_db(app.config) as conn:
        assert conn.execute("SELECT COUNT(*) AS n FROM customers").fetchone()["n"] == 1  # no duplicate customers


def test_search_and_detail(client, employee_token):
    post(client, employee_token, GOOD_CUSTOMER)
    post(client, employee_token, BAD_CUSTOMER)
    found = client.get("/api/assessments?q=ravi", headers=auth(employee_token)).get_json()
    assert found["total"] == 1
    detail = client.get(f"/api/assessments/{found['assessments'][0]['id']}", headers=auth(employee_token)).get_json()
    assert detail["assessment"]["result"]["decision"] == "POOR CREDIT"
    assert client.get("/api/assessments/9999", headers=auth(employee_token)).status_code == 404


def test_customer_self_assessment_is_not_stored(client, customer_token, employee_token):
    r = post(client, customer_token, GOOD_CUSTOMER, "/api/self-assessment")
    assert r.status_code == 200 and r.get_json()["credit_score"]
    assert client.get("/api/assessments", headers=auth(employee_token)).get_json()["total"] == 0


def test_self_assessment_requires_login(client):
    assert client.post("/api/self-assessment", json=GOOD_CUSTOMER).status_code == 401


def test_missing_fields_give_readable_400(client, employee_token):
    payload = {k: v for k, v in GOOD_CUSTOMER.items() if k not in ("cibil_score", "monthly_income")}
    r = post(client, employee_token, payload)
    assert r.status_code == 400
    assert "CIBIL score is required" in r.get_json()["error"]


def test_out_of_range_and_bad_types_rejected(client, employee_token):
    for change in ({"cibil_score": 1200}, {"monthly_income": -5}, {"credit_utilization": "abc"},
                   {"age": 12}, {"employment_type": "pirate"}, {"defaults": 1.5},
                   {"monthly_income": float("nan")}, {"customerEmail": "not-an-email"}):
        r = post(client, employee_token, {**GOOD_CUSTOMER, **change})
        assert r.status_code == 400, change


def test_internal_errors_do_not_leak_details(client, employee_token, app):
    model = app.extensions["model_service"]
    with patch.object(model, "assess", side_effect=RuntimeError("secret internal detail /etc/passwd")):
        r = post(client, employee_token, GOOD_CUSTOMER)
    assert r.status_code == 500
    assert "secret" not in r.get_data(as_text=True)


def test_email_needs_configuration(client, employee_token):
    aid = post(client, employee_token, GOOD_CUSTOMER).get_json()["id"]
    r = client.post(f"/api/assessments/{aid}/email", headers=auth(employee_token))
    assert r.status_code == 503


def test_email_uses_stored_result_not_client_content(client, employee_token, app):
    aid = post(client, employee_token, GOOD_CUSTOMER).get_json()["id"]
    app.config["MAIL_USERNAME"], app.config["MAIL_PASSWORD"] = "bank@example.com", "pw"
    with patch("smtplib.SMTP") as smtp:
        r = client.post(f"/api/assessments/{aid}/email", json={"customerEmail": "attacker@evil.com"},
                        headers=auth(employee_token))
    assert r.status_code == 200
    sent = smtp.return_value.__enter__.return_value.send_message.call_args[0][0]
    assert sent["To"] == "asha@example.com"
    listing = client.get("/api/assessments", headers=auth(employee_token)).get_json()
    assert listing["assessments"][0]["email_sent_at"]


def test_customer_cannot_trigger_email(client, customer_token):
    assert client.post("/api/assessments/1/email", headers=auth(customer_token)).status_code == 403


def test_cors_only_for_configured_origins(client):
    ok = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    bad = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert ok.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
    assert "Access-Control-Allow-Origin" not in bad.headers


def test_health_is_public_and_minimal(client):
    body = client.get("/api/health").get_json()
    assert body["status"] == "ready" and "users" not in body
