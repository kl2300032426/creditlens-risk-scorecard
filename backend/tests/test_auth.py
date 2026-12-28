import hashlib

from database import open_db
from security import verify_password
from tests.conftest import auth, login, register


def test_customer_signup_and_login(client):
    assert register(client).status_code == 201
    r = login(client)
    body = r.get_json()
    assert r.status_code == 200 and body["token"]
    assert "password_hash" not in body["user"]


def test_duplicate_username_rejected(client):
    register(client)
    assert register(client).status_code == 409


def test_weak_password_rejected(client):
    r = register(client, password="short")
    assert r.status_code == 400
    assert "Password" in r.get_json()["error"]


def test_employee_signup_needs_the_configured_invite_code_when_one_is_set(client):
    r = register(client, role="employee", username="emp_a", employee_id="EMP1", invite_code="wrong")
    assert r.status_code == 403
    r = register(client, role="employee", username="emp_a", employee_id="EMP1", invite_code="BANK-2026")
    assert r.status_code == 201


def test_employee_signup_fails_closed_when_no_code_is_configured(app):
    app.config["EMPLOYEE_INVITE_CODE"] = ""
    app.config["ALLOW_OPEN_EMPLOYEE_SIGNUP"] = False
    client = app.test_client()
    r = register(client, role="employee", username="emp_closed", employee_id="EMP2", invite_code="")
    assert r.status_code == 403


def test_employee_signup_allows_open_mode_only_when_explicitly_enabled(app):
    app.config["EMPLOYEE_INVITE_CODE"] = ""
    app.config["ALLOW_OPEN_EMPLOYEE_SIGNUP"] = True
    client = app.test_client()
    r = register(client, role="employee", username="emp_b", employee_id="EMP2", invite_code="")
    assert r.status_code == 201


def test_wrong_password_and_unknown_user_look_the_same(client):
    register(client)
    a = login(client, password="Wrong-pass-1")
    b = login(client, username="nobody")
    assert a.status_code == b.status_code == 401
    assert a.get_json()["error"] == b.get_json()["error"]


def app_limit(client):
    return client.application.config["LOGIN_MAX_ATTEMPTS"]


def test_login_is_locked_after_repeated_failures(client):
    register(client)
    for _ in range(app_limit(client)):
        login(client, password="bad-password")
    r = login(client)  # even the right password is refused now
    assert r.status_code == 429


def test_customer_cannot_log_in_as_employee(client):
    register(client)
    assert login(client, role="employee", employee_id="user1").status_code == 401


def test_endpoints_require_token(client):
    for path in ("/api/auth/me", "/api/assessments", "/api/model"):
        assert client.get(path).status_code == 401
    assert client.get("/api/auth/me", headers=auth("garbage")).status_code == 401


def test_customer_cannot_use_employee_endpoints(client, customer_token):
    assert client.get("/api/assessments", headers=auth(customer_token)).status_code == 403


def test_legacy_sha256_password_still_works_and_is_upgraded(app, client):
    register(client)
    legacy = hashlib.sha256(b"Str0ng-pass!").hexdigest()
    with open_db(app.config) as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE username = 'user1'", (legacy,))
    assert login(client).status_code == 200
    with open_db(app.config) as conn:
        stored = conn.execute("SELECT password_hash FROM users WHERE username = 'user1'").fetchone()["password_hash"]
    assert stored != legacy and verify_password("Str0ng-pass!", stored) == (True, False)


def test_passwords_are_salted(client, app):
    register(client, username="user_a")
    register(client, username="user_b")
    with open_db(app.config) as conn:
        hashes = [r["password_hash"] for r in conn.execute("SELECT password_hash FROM users").fetchall()]
    assert hashes[0] != hashes[1]
