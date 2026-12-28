import pandas as pd
import pytest

from app import create_app
from database import open_db
from ml.fairness import verdict_for_summary
from ml.features import compute_emi_series
from ml.scorecard import emi_for
from schemas import ValidationError, validate_assessment
from scoring import ModelNotAvailable, ModelService
from security import _failures, clear_login_failures, login_locked, record_login_failure, reset_throttle
from tests.conftest import GOOD_CUSTOMER, auth


def test_password_change_revokes_previous_tokens_and_returns_new_token(client, customer_token):
    old_headers = auth(customer_token)
    r = client.post(
        "/api/auth/password",
        json={"current_password": "Str0ng-pass!", "new_password": "N3w-password!"},
        headers=old_headers,
    )
    assert r.status_code == 200
    new_token = r.get_json()["token"]
    assert new_token and new_token != customer_token
    # Old token is immediately invalid.
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    # Newly issued token keeps the active session working.
    assert client.get("/api/auth/me", headers=auth(new_token)).status_code == 200


def test_production_config_rejects_insecure_defaults(tmp_path):
    base = {
        "TESTING": True,
        "DATABASE_PATH": tmp_path / "prod.db",
        "DATABASE_URL": "",
        "APP_ENV": "production",
        "SECRET_KEY": "explicit-prod-secret",
        "CORS_ALLOW_LOCALHOST": False,
        "EMPLOYEE_INVITE_CODE": "PROD-INVITE",
        "ALLOW_OPEN_EMPLOYEE_SIGNUP": False,
        "DEBUG": False,
    }
    with pytest.raises(RuntimeError, match="CORS_ALLOW_LOCALHOST"):
        create_app({**base, "CORS_ALLOW_LOCALHOST": True})
    with pytest.raises(RuntimeError, match="EMPLOYEE_INVITE_CODE"):
        create_app({**base, "EMPLOYEE_INVITE_CODE": ""})
    with pytest.raises(RuntimeError, match="ALLOW_OPEN_EMPLOYEE_SIGNUP"):
        create_app({**base, "ALLOW_OPEN_EMPLOYEE_SIGNUP": True})


def test_login_throttle_is_bounded(app):
    reset_throttle()
    app.config["LOGIN_MAX_TRACKED_KEYS"] = 5
    with app.test_request_context("/api/auth/login"):
        for i in range(20):
            record_login_failure(f"user_{i}")
        assert len(_failures) <= 5
        assert login_locked("user_19") == 0
        clear_login_failures("user_19")


def test_model_sha256_integrity_check_blocks_tampering(app):
    model_path = app.config["MODEL_PATH"]
    # Valid checksum passes.
    svc = ModelService(model_path, require_checksum=True)
    assert svc.name
    # Wrong checksum fails closed.
    with pytest.raises(ModelNotAvailable, match="integrity check failed"):
        ModelService(model_path, expected_sha256="0" * 64)


def test_request_id_header_is_echoed_or_generated(client):
    r1 = client.get("/api/health")
    assert r1.headers.get("X-Request-ID")
    r2 = client.get("/api/health", headers={"X-Request-ID": "trace-abc-123"})
    assert r2.headers.get("X-Request-ID") == "trace-abc-123"
    r3 = client.get("/api/health", headers={"X-Request-ID": "bad header!@#$"})
    assert r3.headers.get("X-Request-ID") and r3.headers.get("X-Request-ID") != "bad header!@#$"


def test_csv_export_neutralizes_tab_and_cr_formulas(app, client, employee_token):
    assert client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token)).status_code == 201
    # Simulate legacy/imported customer name starting with a tab or CR character
    with open_db(app.config) as conn:
        conn.execute("UPDATE customers SET name = ? WHERE email = ?", ("\t=1+1", "asha@example.com"))
    r = client.get("/api/assessments/export.csv", headers=auth(employee_token))
    assert "'\t=1+1" in r.get_data(as_text=True)

    with open_db(app.config) as conn:
        conn.execute("UPDATE customers SET name = ? WHERE email = ?", ("\r=1+1", "asha@example.com"))
    r2 = client.get("/api/assessments/export.csv", headers=auth(employee_token))
    assert "'\r=1+1" in r2.get_data(as_text=True)


def test_employment_years_validated_against_working_age():
    with pytest.raises(ValidationError, match="Employment years"):
        validate_assessment({**GOOD_CUSTOMER, "age": 20, "employment_years": 10})
    clean = validate_assessment({**GOOD_CUSTOMER, "age": 20, "employment_years": 6})
    assert clean["employment_years"] == 6


def test_vectorized_emi_matches_scalar_scorecard_formula():
    amounts = pd.Series([120_000, 500_000, 1_000_000])
    months = pd.Series([12, 36, 60])
    for rate in (0.0, 0.11):
        vec = compute_emi_series(amounts, months, annual_rate=rate)
        for i in range(len(amounts)):
            assert vec.iloc[i] == pytest.approx(emi_for(amounts.iloc[i], int(months.iloc[i]), rate), rel=1e-9)


def test_fairness_verdict_requires_ci_upper_bound_within_limit():
    summary = {
        "passes_four_fifths": True,
        "passes_parity_gap": True,
        "passes_equalized_odds": True,
        "parity_gap_95ci": [0.023, 0.131],
    }
    assert verdict_for_summary(summary) == "REVIEW"
    assert summary["passes_parity_gap_ci"] is False

    summary_ok = {**summary, "parity_gap_95ci": [0.01, 0.08]}
    assert verdict_for_summary(summary_ok) == "PASS"
    assert summary_ok["passes_parity_gap_ci"] is True
