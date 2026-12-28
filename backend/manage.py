"""
Admin commands.  Run from the backend folder:

    python manage.py create-employee --employee-id BANK1001 --name "Asha Rao" \
        --email asha@bank.in --phone 9876543210 --username asha.rao
    python manage.py reset-password --username asha.rao
    python manage.py list-users
    python manage.py seed-demo --assessments 60      # demo accounts + sample history

Employees created here do not need the invite code, so this is the quickest way to get a
working employee login on a new machine.
"""

from __future__ import annotations

import argparse
import getpass
import random
import sys
from datetime import datetime, timedelta, timezone

from config import Config
from database import IntegrityError, init_database, open_db
from repository import save_assessment
from schemas import ValidationError, password_problem, validate_assessment, validate_signup
from security import hash_password

DEMO_PASSWORD = "Demo@12345"
FIRST = ["Aarav", "Asha", "Bhavna", "Chirag", "Divya", "Farhan", "Gita", "Harish", "Isha", "Jayant",
         "Kavya", "Lakshmi", "Mohan", "Neha", "Omkar", "Priya", "Rahul", "Sneha", "Tarun", "Uma",
         "Vikram", "Yamini", "Zoya", "Karthik", "Meera", "Naveen", "Pooja", "Ravi", "Sunita", "Varun"]
LAST = ["Rao", "Sharma", "Iyer", "Nair", "Reddy", "Patel", "Khan", "Gupta", "Menon", "Das",
        "Kumar", "Singh", "Joshi", "Pillai", "Naidu", "Verma", "Bose", "Shetty", "Mehta", "Chowdhury"]


def config() -> dict:
    cfg = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}
    init_database(cfg)
    return cfg


def create_user(cfg, *, role, name, email, phone, username, password, employee_id=None) -> int:
    data = validate_signup({"name": name, "email": email, "phone": phone, "username": username,
                            "password": password, "role": role, "employee_id": employee_id})
    with open_db(cfg) as conn:
        return conn.execute(
            """INSERT INTO users (name, email, phone, username, password_hash, role, employee_id)
               VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id""",
            (data["name"], data["email"], data["phone"], data["username"],
             hash_password(data["password"]), data["role"], data["employee_id"]),
        ).fetchone()["id"]


def ensure_demo_users(cfg) -> int:
    """Create the demo employee and customer if missing. Returns the employee's user id."""
    with open_db(cfg) as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = 'demo.employee'").fetchone()
    if existing:
        return existing["id"]
    employee = create_user(cfg, role="employee", name="Demo Analyst", email="demo.employee@creditlens.example",
                           phone="9000000001", username="demo.employee", password=DEMO_PASSWORD,
                           employee_id="BANK1001")
    try:
        create_user(cfg, role="customer", name="Demo Customer", email="demo.customer@creditlens.example",
                    phone="9000000002", username="demo.customer", password=DEMO_PASSWORD)
    except IntegrityError:
        pass
    return employee


def seed_assessments(cfg, employee_id: int, count: int, seed: int = 7) -> int:
    """Score real rows from the training data and spread them over the last five months."""
    import pandas as pd

    from ml.data import load_dataset
    from scoring import ModelService

    model = ModelService(cfg["MODEL_PATH"])
    rng = random.Random(seed)
    frame = load_dataset().sample(frac=1, random_state=seed)
    frame["employment_years"] = frame["employment_years"].fillna(frame["employment_years"].median())
    frame["savings_balance"] = frame["savings_balance"].fillna(frame["savings_balance"].median())
    now = datetime.now(timezone.utc)
    made = 0
    with open_db(cfg) as conn:
        for _, row in frame.iterrows():
            if made >= count:
                break
            record = {k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in row.items()}
            try:
                clean = validate_assessment(record)
            except ValidationError:
                continue
            first, last = rng.choice(FIRST), rng.choice(LAST)
            when = now - timedelta(days=int(150 * rng.random() ** 1.6), hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            save_assessment(
                conn, name=f"{first} {last}", email=f"{first}.{last}{rng.randint(10, 9999)}@example.com".lower(),
                assessed_by=employee_id, clean=clean, result=model.assess(clean),
                model_name=model.name, model_version=model.version, created_at=when.strftime("%Y-%m-%d %H:%M:%S"))
            made += 1
    return made


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="CreditLens admin commands")
    sub = parser.add_subparsers(dest="command", required=True)

    emp = sub.add_parser("create-employee", help="Create an employee account (no invite code needed)")
    for flag in ("employee-id", "name", "email", "phone", "username", "password"):
        emp.add_argument(f"--{flag}")

    rp = sub.add_parser("reset-password", help="Set a new password for a user")
    rp.add_argument("--username", required=True)
    rp.add_argument("--password")

    sub.add_parser("list-users", help="Show all accounts")

    seed = sub.add_parser("seed-demo", help="Create demo accounts and sample assessments")
    seed.add_argument("--assessments", type=int, default=60, help="how many sample assessments (default 60)")

    outbox_cmd = sub.add_parser("process-outbox", help="Send pending queued assessment emails")
    outbox_cmd.add_argument("--limit", type=int, default=25, help="max messages to process (default 25)")

    args = parser.parse_args(argv)
    cfg = config()

    if args.command == "create-employee":
        ask = lambda label, value: value or input(f"{label}: ").strip()
        password = args.password or getpass.getpass("Password (min 8 characters): ")
        try:
            create_user(cfg, role="employee", name=ask("Full name", args.name), email=ask("E-mail", args.email),
                        phone=ask("Phone", args.phone), username=ask("Username", args.username),
                        password=password, employee_id=ask("Employee ID", args.employee_id))
        except ValidationError as err:
            print("Could not create the account:\n - " + "\n - ".join(err.problems))
            return 1
        except IntegrityError:
            print("An account with that username, e-mail or employee ID already exists.")
            return 1
        print("Employee account created. Sign in with the Employee ID and the password.")

    elif args.command == "reset-password":
        password = args.password or getpass.getpass("New password: ")
        problem = password_problem(password, args.username)
        if problem:
            print(problem)
            return 1
        with open_db(cfg) as conn:
            done = conn.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (args.username,)).fetchone()
            if not done:
                print("No user with that username.")
                return 1
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), done["id"]))
        print("Password updated.")

    elif args.command == "list-users":
        with open_db(cfg) as conn:
            for u in conn.execute("SELECT username, role, employee_id, name, email FROM users ORDER BY id").fetchall():
                print(f"{u['role']:<9} {u['username']:<20} {u['employee_id'] or '-':<12} {u['name']} <{u['email']}>")

    elif args.command == "seed-demo":
        employee = ensure_demo_users(cfg)
        made = seed_assessments(cfg, employee, args.assessments) if args.assessments else 0
        print(f"Demo employee   Employee ID: BANK1001   Password: {DEMO_PASSWORD}")
        print(f"Demo customer   Username: demo.customer   Password: {DEMO_PASSWORD}")
        print(f"Added {made} sample assessments.")

    elif args.command == "process-outbox":
        from outbox import process_outbox

        stats = process_outbox(cfg, limit=args.limit)
        print(f"Outbox processed: {stats}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
