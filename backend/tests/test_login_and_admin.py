import pytest

import manage
from tests.conftest import GOOD_CUSTOMER, auth, login, register


def test_employee_login_ignores_letter_case_and_spaces(client):
    register(client, role="employee", username="asha", employee_id="BANK1001", invite_code="BANK-2026")
    for typed in ("BANK1001", "bank1001", "  Bank1001 "):
        r = login(client, role="employee", username=typed, employee_id=typed)
        assert r.status_code == 200, typed
        assert r.get_json()["user"]["role"] == "employee"


def test_customer_login_ignores_letter_case(client):
    register(client, username="Ravi.Shankar")
    assert login(client, username="ravi.shankar").status_code == 200


def test_signup_reports_which_field_is_taken(client):
    register(client, username="asha", employee_id="BANK1", role="employee", invite_code="BANK-2026")
    same_user = register(client, username="ASHA", employee_id="BANK2", role="employee", invite_code="BANK-2026")
    assert same_user.status_code == 409 and "username" in same_user.get_json()["error"]
    same_id = register(client, username="other", employee_id="bank1", role="employee", invite_code="BANK-2026")
    assert same_id.status_code == 409 and "employee ID" in same_id.get_json()["error"]


def test_failed_login_message_names_the_right_field(client):
    r = login(client, role="employee", username="NOPE1", employee_id="NOPE1")
    assert r.status_code == 401 and "Employee ID" in r.get_json()["error"]


def test_employee_can_open_dashboard_data_right_after_login(client, employee_token):
    assert client.get("/api/auth/me", headers=auth(employee_token)).get_json()["user"]["role"] == "employee"
    assert client.get("/api/assessments/summary", headers=auth(employee_token)).status_code == 200


def test_localhost_on_any_port_can_call_the_api_but_other_sites_cannot(client):
    for origin in ("http://localhost:5174", "http://127.0.0.1:3000"):
        assert client.get("/api/health", headers={"Origin": origin}).headers.get("Access-Control-Allow-Origin") == origin
    assert "Access-Control-Allow-Origin" not in client.get("/api/health", headers={"Origin": "https://evil.example"}).headers


def test_localhost_cors_can_be_switched_off(app):
    app.config["CORS_ALLOW_LOCALHOST"] = False
    from app import create_app
    strict = create_app({"TESTING": True, "DATABASE_PATH": app.config["DATABASE_PATH"], "DATABASE_URL": app.config["DATABASE_URL"],
                         "SECRET_KEY": "x", "CORS_ALLOW_LOCALHOST": False, "CORS_ORIGINS": ["https://bank.example"]})
    c = strict.test_client()
    assert "Access-Control-Allow-Origin" not in c.get("/api/health", headers={"Origin": "http://localhost:5173"}).headers
    assert c.get("/api/health", headers={"Origin": "https://bank.example"}).headers["Access-Control-Allow-Origin"] == "https://bank.example"


def test_password_change(client, customer_token):
    h = auth(customer_token)
    assert client.post("/api/auth/password", json={"current_password": "wrong-one", "new_password": "N3w-password!"}, headers=h).status_code == 403
    assert client.post("/api/auth/password", json={"current_password": "Str0ng-pass!", "new_password": "short"}, headers=h).status_code == 400
    assert client.post("/api/auth/password", json={"current_password": "Str0ng-pass!", "new_password": "N3w-password!"}, headers=h).status_code == 200
    assert login(client, password="Str0ng-pass!").status_code == 401
    assert login(client, password="N3w-password!").status_code == 200


def test_csv_export_is_employee_only_and_safe(client, employee_token, customer_token):
    evil = {**GOOD_CUSTOMER, "customerName": "=HYPERLINK(\"http://evil\")", "customerEmail": "x@example.com"}
    client.post("/api/assessments", json=evil, headers=auth(employee_token))
    assert client.get("/api/assessments/export.csv", headers=auth(customer_token)).status_code == 403
    r = client.get("/api/assessments/export.csv", headers=auth(employee_token))
    text = r.get_data(as_text=True)
    assert r.mimetype == "text/csv" and text.splitlines()[0].startswith("reference,created_at_utc")
    assert "CL-10001" in text and "'=HYPERLINK" in text and ",=HYPERLINK" not in text


def test_health_shows_model_quality_publicly(client):
    body = client.get("/api/health").get_json()
    assert 0.9 < body["test_auc"] <= 1 and 0.8 < body["test_accuracy"] <= 1


def test_manage_creates_an_employee_who_can_log_in_without_invite_code(app, client):
    manage.create_user(app.config, role="employee", name="Kiran Bose", email="kiran@bank.in", phone="9876543210",
                       username="kiran.bose", password="Adm1n-pass!", employee_id="BANK7")
    r = login(client, role="employee", username="bank7", employee_id="bank7", password="Adm1n-pass!")
    assert r.status_code == 200


def test_seed_demo_fills_the_dashboard(app, client):
    employee = manage.ensure_demo_users(app.config)
    assert manage.ensure_demo_users(app.config) == employee          # safe to run twice
    assert manage.seed_assessments(app.config, employee, 12) == 12
    token = login(client, role="employee", username="BANK1001", employee_id="BANK1001", password=manage.DEMO_PASSWORD).get_json()["token"]
    s = client.get("/api/assessments/summary", headers=auth(token)).get_json()["summary"]
    assert s["total"] == 12 and sum(m["count"] for m in s["monthly"]) == 12
    assert len(s["by_band"]) >= 2, "sample data should include more than one risk level"
    login_customer = login(client, username="demo.customer", password=manage.DEMO_PASSWORD)
    assert login_customer.status_code == 200
