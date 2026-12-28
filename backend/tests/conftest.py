import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from security import reset_throttle  # noqa: E402

GOOD_CUSTOMER = {
    "customerName": "Asha Rao", "customerEmail": "asha@example.com",
    "age": 34, "sex": "female", "employment_type": "salaried", "employment_years": 8,
    "monthly_income": 95000, "cibil_score": 790, "past_loans": 4, "on_time_payments": 70,
    "late_payments": 0, "defaults": 0, "existing_loans": 1, "existing_emi": 9000,
    "credit_utilization": 0.15, "dti_ratio": 0.18, "bank_balance": 450000,
    "savings_balance": 300000, "new_loan_amount": 250000, "loan_duration_months": 36,
    "loan_purpose": "home", "identity_verified": 1, "address_verified": 1,
    "employment_verified": 1, "background_verified": 1, "collateral_available": 1,
}

BAD_CUSTOMER = {
    **GOOD_CUSTOMER, "customerName": "Ravi Kumar", "customerEmail": "ravi@example.com",
    "sex": "male", "cibil_score": 590, "late_payments": 12, "defaults": 2, "existing_loans": 4,
    "existing_emi": 40000, "credit_utilization": 0.85, "dti_ratio": 0.75,
    "savings_balance": 5000, "bank_balance": 20000, "monthly_income": 30000,
    "new_loan_amount": 900000, "collateral_available": 0, "on_time_payments": 10,
}


TEST_PG = os.getenv("TEST_DATABASE_URL", "")  # set to run the whole suite on PostgreSQL


def _reset_postgres():
    import psycopg

    with psycopg.connect(TEST_PG, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS email_outbox, manual_reviews, audit_logs, assessments, customers, users CASCADE")


@pytest.fixture()
def app(tmp_path):
    reset_throttle()
    if TEST_PG:
        _reset_postgres()
    return create_app({
        "DATABASE_URL": TEST_PG,
        "TESTING": True,
        "DATABASE_PATH": tmp_path / "test.db",
        "SECRET_KEY": "test-secret",
        "EMPLOYEE_INVITE_CODE": "BANK-2026",
        "MAIL_USERNAME": "", "MAIL_PASSWORD": "",
    })


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, role="customer", username="user1", password="Str0ng-pass!", **extra):
    payload = {"name": "Test User", "email": f"{username}@example.com", "phone": "9876543210",
               "username": username, "password": password, "role": role, **extra}
    return client.post("/api/auth/signup", json=payload)


def login(client, role="customer", username="user1", password="Str0ng-pass!", employee_id=None):
    body = {"role": role, "username": username, "password": password}
    if employee_id:
        body["employee_id"] = employee_id
    return client.post("/api/auth/login", json=body)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def customer_token(client):
    register(client)
    return login(client).get_json()["token"]


@pytest.fixture()
def employee_token(client):
    register(client, role="employee", username="emp1", employee_id="EMP001", invite_code="BANK-2026")
    return login(client, role="employee", username="emp1", employee_id="EMP001").get_json()["token"]


# A poor but realistic applicant (not so extreme that every change is invisible).
MODERATE_CUSTOMER = {
    **GOOD_CUSTOMER, "customerName": "Meena Iyer", "customerEmail": "meena@example.com",
    "cibil_score": 655, "late_payments": 5, "existing_loans": 2, "existing_emi": 18000,
    "credit_utilization": 0.55, "dti_ratio": 0.45, "savings_balance": 40000,
    "bank_balance": 90000, "monthly_income": 60000, "new_loan_amount": 400000,
    "on_time_payments": 30,
}
