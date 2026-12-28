"""Input validation. Every request field is checked before it reaches the model."""

from __future__ import annotations

import math
import re

EMPLOYMENT_TYPES = ["salaried", "self_employed", "business", "contract"]
LOAN_PURPOSES = [
    "home", "vehicle", "education", "personal",
    "business", "consumer", "home_improvement", "medical",
]
SEX_VALUES = ["male", "female", "other"]

# name: (kind, minimum, maximum)   kind: "int" | "float" | "flag"
NUMERIC_RULES = {
    "age": ("int", 18, 100),
    "employment_years": ("float", 0, 60),
    "monthly_income": ("float", 1_000, 10_000_000),
    "cibil_score": ("int", 300, 900),
    "past_loans": ("int", 0, 100),
    "on_time_payments": ("int", 0, 2_000),
    "late_payments": ("int", 0, 2_000),
    "defaults": ("int", 0, 100),
    "existing_loans": ("int", 0, 50),
    "existing_emi": ("float", 0, 10_000_000),
    "credit_utilization": ("float", 0, 2),
    "dti_ratio": ("float", 0, 5),
    "bank_balance": ("float", 0, 1_000_000_000),
    "savings_balance": ("float", 0, 1_000_000_000),
    "new_loan_amount": ("float", 1_000, 1_000_000_000),
    "loan_duration_months": ("int", 1, 600),
    "identity_verified": ("flag", 0, 1),
    "address_verified": ("flag", 0, 1),
    "employment_verified": ("flag", 0, 1),
    "background_verified": ("flag", 0, 1),
    "collateral_available": ("flag", 0, 1),
}

LABELS = {
    "age": "Age", "employment_years": "Employment years", "monthly_income": "Monthly income",
    "cibil_score": "CIBIL score", "past_loans": "Past loans",
    "on_time_payments": "On-time payments", "late_payments": "Late payments",
    "defaults": "Defaults", "existing_loans": "Existing loans", "existing_emi": "Existing EMI",
    "credit_utilization": "Credit utilization", "dti_ratio": "Debt-to-income ratio",
    "bank_balance": "Bank balance", "savings_balance": "Savings balance",
    "new_loan_amount": "Loan amount", "loan_duration_months": "Loan duration (months)",
    "identity_verified": "Identity verified", "address_verified": "Address verified",
    "employment_verified": "Employment verified", "background_verified": "Background verified",
    "collateral_available": "Collateral available",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
PHONE_RE = re.compile(r"^[0-9+()\-\s]{7,20}$")


class ValidationError(ValueError):
    """Raised with a list of readable problems."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def _number(value, kind):
    if isinstance(value, bool):
        if kind == "flag":
            return int(value)
        raise ValueError("must be a number")
    if isinstance(value, str):
        value = value.strip()
        if value == "":
            raise ValueError("is required")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("must be a number") from None
    if math.isnan(number) or math.isinf(number):
        raise ValueError("must be a real number")
    if kind in ("int", "flag"):
        if number != int(number):
            raise ValueError("must be a whole number")
        return int(number)
    return number


def validate_assessment(data: dict, require_sex: bool = False) -> dict:
    """Return a clean dict of model inputs, or raise ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError(["Request body must be a JSON object."])

    problems: list[str] = []
    clean: dict = {}

    for field, (kind, low, high) in NUMERIC_RULES.items():
        label = LABELS[field]
        if field not in data or data[field] is None:
            problems.append(f"{label} is required.")
            continue
        try:
            value = _number(data[field], kind)
        except ValueError as exc:
            problems.append(f"{label} {exc}.")
            continue
        if kind == "flag" and value not in (0, 1):
            problems.append(f"{label} must be 0 or 1.")
        elif not (low <= value <= high):
            problems.append(f"{label} must be between {low:,} and {high:,}.")
        else:
            clean[field] = value

    for field, allowed in (("employment_type", EMPLOYMENT_TYPES), ("loan_purpose", LOAN_PURPOSES)):
        value = str(data.get(field, "")).strip().lower()
        if value not in allowed:
            problems.append(f"{field.replace('_', ' ').capitalize()} must be one of: {', '.join(allowed)}.")
        else:
            clean[field] = value

    sex = data.get("sex")
    if sex in (None, ""):
        if require_sex:
            problems.append("Sex is required.")
        clean["sex"] = None
    elif str(sex).strip().lower() in SEX_VALUES:
        clean["sex"] = str(sex).strip().lower()
    else:
        problems.append(f"Sex must be one of: {', '.join(SEX_VALUES)}.")

    # Cross-field checks for things that are impossible, not merely unusual.
    if not problems:
        max_emp_years = max(0, clean["age"] - 14)
        if clean["employment_years"] > max_emp_years:
            problems.append(f"Employment years cannot exceed {max_emp_years} for age {clean['age']}.")
        if clean["late_payments"] + clean["on_time_payments"] > 0 and clean["past_loans"] == 0:
            problems.append("Payment history is present but past loans is 0.")

    if problems:
        raise ValidationError(problems)
    return clean


def validate_customer_identity(data: dict) -> tuple[str, str]:
    name = str(data.get("customerName", "")).strip()
    email = str(data.get("customerEmail", "")).strip().lower()
    problems = []
    if not (2 <= len(name) <= 100):
        problems.append("Customer name must be 2 to 100 characters.")
    if not EMAIL_RE.match(email) or len(email) > 254:
        problems.append("Customer email is not valid.")
    if problems:
        raise ValidationError(problems)
    return name, email


def password_problem(password: str, username: str = "") -> str | None:
    """Return a readable problem with the password, or None if it is acceptable."""
    if len(password) < 8 or len(password) > 128:
        return "Password must be 8 to 128 characters."
    if password.lower() in {"password", "12345678", "password1", "qwerty123"} or (
        username and password.lower() == username.lower()
    ):
        return "Password is too easy to guess."
    return None


def validate_signup(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValidationError(["Request body must be a JSON object."])
    problems = []
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "customer")).strip().lower()
    employee_id = str(data.get("employee_id", "") or "").strip()

    if not (2 <= len(name) <= 100):
        problems.append("Name must be 2 to 100 characters.")
    if not EMAIL_RE.match(email) or len(email) > 254:
        problems.append("Email is not valid.")
    if not PHONE_RE.match(phone):
        problems.append("Phone number is not valid.")
    if not USERNAME_RE.match(username):
        problems.append("Username must be 3-32 characters: letters, numbers, dot, dash or underscore.")
    problem = password_problem(password, username)
    if problem:
        problems.append(problem)
    if role not in ("customer", "employee"):
        problems.append("Role must be customer or employee.")
    if role == "employee" and not re.match(r"^[A-Za-z0-9_-]{3,32}$", employee_id):
        problems.append("Employee ID must be 3-32 letters, numbers, dash or underscore.")

    if problems:
        raise ValidationError(problems)
    return {
        "name": name, "email": email, "phone": phone, "username": username,
        "password": password, "role": role,
        "employee_id": employee_id if role == "employee" else None,
        "invite_code": str(data.get("invite_code", "") or "").strip(),
    }
