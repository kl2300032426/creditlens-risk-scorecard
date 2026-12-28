"""
CreditLens - REST API.

Start it (from the backend folder):

    python app.py                         # development
    gunicorn "app:create_app()"           # production (never use debug mode)
"""

from __future__ import annotations

import csv
import hmac
import io
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, Response, g, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from database import IntegrityError, init_database, iso_utc, open_db
from mailer import MailNotConfigured, send_assessment_email
from ml.drift import evaluate_score_drift, load_baseline_scores
from observability import configure_logging
from outbox import enqueue_assessment_email
from schemas import (ValidationError, password_problem, validate_assessment,
                     validate_customer_identity, validate_signup)
from scoring import ModelNotAvailable, ModelService
from paths import REPORTS_DIR
from repository import find_assessment_by_idempotency_key, record_audit, save_assessment
from security import (
    clear_login_failures,
    hash_password,
    issue_token,
    login_locked,
    login_required,
    record_login_failure,
    verify_password,
)

log = logging.getLogger("creditguard")

# Used so that "unknown user" and "wrong password" take the same time.
_DUMMY_HASH = hash_password("not-a-real-password")

PUBLIC_USER_FIELDS = ("id", "name", "email", "phone", "username", "role", "employee_id")


def public_user(row: dict) -> dict:
    return {k: row[k] for k in PUBLIC_USER_FIELDS}


def ok(**payload):
    return jsonify(success=True, **payload)


def fail(message: str, status: int = 400, **extra):
    return jsonify(success=False, error=message, **extra), status


_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
CSV_EXPORT_LIMIT = 10_000


def _validate_runtime_config(cfg) -> None:
    if not cfg.get("IS_PRODUCTION"):
        return
    issues = []
    if cfg.get("DEBUG"):
        issues.append("FLASK_DEBUG must be false in production.")
    if cfg.get("SECRET_KEY_WAS_GENERATED"):
        issues.append("SECRET_KEY must be explicitly configured in production.")
    if cfg.get("ALLOW_OPEN_EMPLOYEE_SIGNUP"):
        issues.append("ALLOW_OPEN_EMPLOYEE_SIGNUP must be false in production.")
    if cfg.get("CORS_ALLOW_LOCALHOST"):
        issues.append("CORS_ALLOW_LOCALHOST must be false in production.")
    if not cfg.get("EMPLOYEE_INVITE_CODE"):
        issues.append("EMPLOYEE_INVITE_CODE must be configured in production.")
    if issues:
        raise RuntimeError("Insecure production configuration: " + " ".join(issues))


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    if overrides and "APP_ENV" in overrides:
        app.config["IS_PRODUCTION"] = str(app.config["APP_ENV"]).strip().lower() in {"prod", "production"}
    if overrides and "SECRET_KEY" in overrides:
        app.config["SECRET_KEY_WAS_GENERATED"] = False
    _validate_runtime_config(app.config)

    proxy_count = int(app.config.get("TRUST_PROXY_COUNT", 0))
    if proxy_count > 0:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_count, x_proto=proxy_count, x_host=proxy_count)

    configure_logging(app)
    if app.config.get("SECRET_KEY_WAS_GENERATED"):
        log.warning("SECRET_KEY is not set: using a temporary key. Logins reset on restart.")
    if not app.config["EMPLOYEE_INVITE_CODE"]:
        if app.config.get("ALLOW_OPEN_EMPLOYEE_SIGNUP"):
            log.warning("ALLOW_OPEN_EMPLOYEE_SIGNUP=true: employee sign-up is OPEN to anyone.")
        else:
            log.info("EMPLOYEE_INVITE_CODE is not set: self-service employee sign-up is disabled (fail-closed).")

    origins = list(app.config["CORS_ORIGINS"])
    if app.config["CORS_ALLOW_LOCALHOST"]:
        origins.append(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")
    CORS(
        app,
        origins=origins,
        allow_headers=["Content-Type", "Authorization", "X-Request-ID", "Idempotency-Key"],
        expose_headers=["X-Request-ID", "X-Export-Truncated", "X-Idempotent-Replay"],
        max_age=600,
    )
    init_database(app.config)
    model: ModelService = ModelService(
        app.config["MODEL_PATH"],
        expected_sha256=app.config.get("MODEL_SHA256", ""),
        require_checksum=bool(app.config.get("REQUIRE_MODEL_CHECKSUM", False)),
    )
    app.extensions["model_service"] = model
    log.info("Loaded model: %s (%s)", model.name, model.version)

    def database():
        return open_db(app.config)

    def audit(conn, action: str, *, user_id=None, resource_type=None, resource_id=None, metadata=None):
        record_audit(
            conn,
            action=action,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=getattr(g, "request_id", None),
            ip_address=request.remote_addr,
            metadata=metadata,
        )

    def clean_row(row) -> dict:
        """Plain dict with ISO timestamps, whichever database the row came from."""
        out = dict(row)
        for key in ("created_at", "email_sent_at"):
            if key in out:
                out[key] = iso_utc(out[key])
        return out

    # ------------------------------------------------------------------
    # Cross-cutting behaviour
    # ------------------------------------------------------------------
    @app.before_request
    def attach_request_id():
        incoming = request.headers.get("X-Request-ID", "").strip()
        g.request_id = incoming if _REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        return response

    @app.errorhandler(ValidationError)
    def handle_validation(err: ValidationError):
        return fail(" ".join(err.problems), 400, errors=err.problems)

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        return fail(err.description or err.name, err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.path)
        return fail("Something went wrong on our side. Please try again.", 500)

    def json_body() -> dict:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValidationError(["Send a JSON object in the request body."])
        return data

    # ------------------------------------------------------------------
    # Health and model info
    # ------------------------------------------------------------------
    @app.get("/api/live")
    def liveness():
        return ok(status="alive")

    @app.get("/api/ready")
    def readiness():
        try:
            with database() as conn:
                conn.execute("SELECT 1").fetchone()
        except Exception:
            log.exception("Readiness DB check failed")
            return fail("Database is not reachable.", 503, status="not_ready", db="down")
        return ok(status="ready", db="up", model=model.name, model_version=model.version)

    @app.get("/api/health")
    def health():
        quality = model.metadata.get("test_metrics", {})
        return ok(status="ready", model=model.name, model_version=model.version,
                  test_auc=round(quality.get("roc_auc", 0), 4), test_accuracy=round(quality.get("accuracy", 0), 4))

    @app.get("/api/model")
    @login_required()
    def model_info():
        return ok(model=model.info())

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    @app.post("/api/auth/signup")
    def signup():
        data = validate_signup(json_body())

        if data["role"] == "employee":
            expected = app.config["EMPLOYEE_INVITE_CODE"]
            if expected:
                if not hmac.compare_digest(data["invite_code"].encode(), expected.encode()):
                    return fail("The employee invite code is not correct.", 403)
            elif not app.config.get("ALLOW_OPEN_EMPLOYEE_SIGNUP"):
                return fail("Employee self-registration is disabled. Contact an administrator.", 403)

        try:
            with database() as conn:
                taken = conn.execute(
                    """SELECT username, email, employee_id FROM users
                       WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)
                          OR (employee_id IS NOT NULL AND LOWER(employee_id) = LOWER(?))""",
                    (data["username"], data["email"], data["employee_id"] or ""),
                ).fetchone()
                if taken:
                    if taken["username"].lower() == data["username"].lower():
                        return fail("That username is already taken.", 409)
                    if taken["email"].lower() == data["email"].lower():
                        return fail("An account with that e-mail already exists.", 409)
                    return fail("That employee ID is already registered.", 409)
                cur = conn.execute(
                    """INSERT INTO users (name, email, phone, username, password_hash, role, employee_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id""",
                    (data["name"], data["email"], data["phone"], data["username"],
                     hash_password(data["password"]), data["role"], data["employee_id"]),
                ).fetchone()
                audit(conn, "SIGNUP", user_id=cur["id"], resource_type="user", resource_id=cur["id"],
                      metadata={"role": data["role"]})
        except IntegrityError:
            return fail("That username, email or employee ID is already registered.", 409)

        return ok(message="Account created successfully."), 201

    @app.post("/api/auth/login")
    def login():
        data = json_body()
        role = str(data.get("role", "customer")).lower()
        password = str(data.get("password", ""))
        if role not in ("customer", "employee"):
            return fail("Role must be customer or employee.")

        if role == "employee":
            identity = str(data.get("employee_id") or data.get("username") or "").strip()
            column = "employee_id"
        else:
            identity = str(data.get("username") or "").strip()
            column = "username"
        if not identity or not password:
            return fail("Enter your login ID and password.")

        wait = login_locked(identity)
        if wait:
            return fail(f"Too many failed attempts. Try again in {wait // 60 + 1} minute(s).", 429)

        with database() as conn:
            row = conn.execute(
                f"SELECT * FROM users WHERE LOWER({column}) = LOWER(?) AND role = ?", (identity, role)
            ).fetchone()
            valid, needs_upgrade = verify_password(password, row["password_hash"] if row else _DUMMY_HASH)
            if row and valid and needs_upgrade:
                conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                             (hash_password(password), row["id"]))

        if not (row and valid):
            record_login_failure(identity)
            with database() as conn:
                audit(conn, "LOGIN_FAILED", resource_type="auth", metadata={"role": role})
            label = "Employee ID" if role == "employee" else "username"
            return fail(f"Invalid {label} or password.", 401)

        clear_login_failures(identity)
        user = dict(row)
        tv = int(user.get("token_version") or 1)
        with database() as conn:
            audit(conn, "LOGIN_SUCCESS", user_id=user["id"], resource_type="user", resource_id=user["id"],
                  metadata={"role": user["role"]})
        return ok(message="Login successful.", token=issue_token(user["id"], user["role"], tv),
                  user=public_user(user))

    @app.post("/api/auth/password")
    @login_required()
    def change_password():
        data = json_body()
        current, new = str(data.get("current_password", "")), str(data.get("new_password", ""))
        valid, _ = verify_password(current, g.user["password_hash"])
        if not valid:
            return fail("Your current password is not correct.", 403)
        problem = password_problem(new, g.user["username"])
        if problem:
            return fail(problem)
        if new == current:
            return fail("Choose a password different from the current one.")
        new_tv = int(g.user.get("token_version") or 1) + 1
        with database() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, token_version = ? WHERE id = ?",
                (hash_password(new), new_tv, g.user["id"]),
            )
            audit(conn, "PASSWORD_CHANGE", user_id=g.user["id"], resource_type="user", resource_id=g.user["id"])
        return ok(
            message="Password updated. Other sessions have been signed out.",
            token=issue_token(g.user["id"], g.user["role"], new_tv),
        )

    @app.get("/api/auth/me")
    @login_required()
    def me():
        return ok(user=public_user(g.user))

    # ------------------------------------------------------------------
    # Assessments
    # ------------------------------------------------------------------
    @app.post("/api/assessments")
    @login_required("employee")
    def create_assessment():
        body = json_body()
        name, email = validate_customer_identity(body)
        clean = validate_assessment(body)
        idem_key = request.headers.get("Idempotency-Key", "").strip() or None
        if idem_key is not None and not _REQUEST_ID_RE.match(idem_key):
            return fail("Idempotency-Key must be 1-64 characters: letters, numbers, dot, dash or underscore.", 400)

        if idem_key:
            with database() as conn:
                existing = find_assessment_by_idempotency_key(conn, idem_key)
            if existing:
                stored = json.loads(existing["result_json"] or "{}")
                resp = ok(id=existing["id"], customer={"name": existing["customer_name"], "email": existing["customer_email"]}, **stored)
                resp.headers["X-Idempotent-Replay"] = "true"
                return resp, 200

        result = model.assess(clean)
        try:
            with database() as conn:
                assessment_id = save_assessment(
                    conn, name=name, email=email, assessed_by=g.user["id"], clean=clean, result=result,
                    model_name=model.name, model_version=model.version, idempotency_key=idem_key)
                audit(conn, "ASSESSMENT_CREATED", user_id=g.user["id"], resource_type="assessment",
                      resource_id=assessment_id, metadata={
                          "risk_band": result["risk_band"],
                          "recommendation": result["recommendation"]["action"],
                          "model_version": model.version,
                      })
        except IntegrityError:
            if not idem_key:
                raise
            with database() as conn:
                existing = find_assessment_by_idempotency_key(conn, idem_key)
            if not existing:
                raise
            stored = json.loads(existing["result_json"] or "{}")
            resp = ok(id=existing["id"], customer={"name": existing["customer_name"], "email": existing["customer_email"]}, **stored)
            resp.headers["X-Idempotent-Replay"] = "true"
            return resp, 200

        return ok(id=assessment_id, customer={"name": name, "email": email}, **result), 201

    @app.post("/api/self-assessment")
    @login_required("customer", "employee")
    def self_assessment():
        """Calculation only. Nothing is stored."""
        clean = validate_assessment(json_body())
        return ok(**model.assess(clean))

    @app.get("/api/assessments")
    @login_required("employee")
    def list_assessments():
        try:
            limit = min(max(int(request.args.get("limit", 50)), 1), 200)
            offset = max(int(request.args.get("offset", 0)), 0)
        except ValueError:
            return fail("limit and offset must be whole numbers.")
        search = request.args.get("q", "").strip().lower()
        action = request.args.get("recommendation", "").strip()
        cursor = request.args.get("cursor", "").strip()
        clauses, params = [], []
        if search:
            clauses.append("(LOWER(c.name) LIKE ? OR LOWER(c.email) LIKE ?)")
            params += [f"%{search}%", f"%{search}%"]
        if action:
            clauses.append("a.recommendation = ?")
            params.append(action)
        count_where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        count_params = list(params)

        use_cursor = False
        if cursor:
            if "|" not in cursor:
                return fail("Invalid cursor format. Expected '<created_at>|<id>'.", 400)
            c_ts, c_id_raw = cursor.rsplit("|", 1)
            try:
                c_id = int(c_id_raw)
            except ValueError:
                return fail("Invalid cursor id.", 400)
            clauses.append("(a.created_at < ? OR (a.created_at = ? AND a.id < ?))")
            params += [c_ts, c_ts, c_id]
            use_cursor = True

        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        fetch_limit = limit + 1
        sql_offset = 0 if use_cursor else offset

        with database() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS n FROM assessments a JOIN customers c ON c.id = a.customer_id {count_where}",
                count_params,
            ).fetchone()["n"]
            rows = conn.execute(
                f"""SELECT a.id, c.name AS customer_name, c.email AS customer_email,
                           a.decision, a.risk_label, a.risk_band, a.recommendation, a.risk_score,
                           a.good_credit_probability, a.poor_credit_probability,
                           a.new_loan_amount, a.model_name, a.email_sent_at, a.created_at,
                           u.name AS assessed_by
                    FROM assessments a
                    JOIN customers c ON c.id = a.customer_id
                    LEFT JOIN users u ON u.id = a.assessed_by
                    {where}
                    ORDER BY a.created_at DESC, a.id DESC
                    LIMIT ? OFFSET ?""",
                [*params, fetch_limit, sql_offset],
            ).fetchall()
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        next_cursor = None
        if has_more and page_rows:
            last = page_rows[-1]
            next_cursor = f"{last['created_at']}|{last['id']}"
        return ok(assessments=[clean_row(r) for r in page_rows], total=total, limit=limit,
                  offset=sql_offset, next_cursor=next_cursor)

    @app.get("/api/assessments/<int:assessment_id>")
    @login_required("employee")
    def get_assessment(assessment_id: int):
        with database() as conn:
            row = conn.execute(
                """SELECT a.*, c.name AS customer_name, c.email AS customer_email
                   FROM assessments a JOIN customers c ON c.id = a.customer_id
                   WHERE a.id = ?""", (assessment_id,)).fetchone()
            review = None
            if row is not None:
                review = conn.execute(
                    """SELECT r.id, r.assessment_id, r.reviewer_id, u.name AS reviewer_name,
                              r.decision, r.approved_amount, r.reason, r.created_at
                       FROM manual_reviews r JOIN users u ON u.id = r.reviewer_id
                       WHERE r.assessment_id = ?""",
                    (assessment_id,),
                ).fetchone()
                audit(conn, "ASSESSMENT_VIEWED", user_id=g.user["id"], resource_type="assessment", resource_id=assessment_id)
        if row is None:
            return fail("Assessment not found.", 404)
        record = clean_row(row)
        record["result"] = json.loads(record.pop("result_json") or "null")
        record["manual_review"] = clean_row(review) if review else None
        return ok(assessment=record)

    @app.post("/api/assessments/<int:assessment_id>/review")
    @login_required("employee")
    def submit_manual_review(assessment_id: int):
        body = json_body()
        decision = str(body.get("decision", "")).strip().lower()
        reason = str(body.get("reason", "")).strip()
        approved_amount = body.get("approved_amount")
        if decision not in ("approve", "approve_reduced", "decline"):
            return fail("Decision must be approve, approve_reduced or decline.", 400)
        if not (10 <= len(reason) <= 1000):
            return fail("Provide a justification reason between 10 and 1,000 characters.", 400)
        if decision == "approve_reduced":
            try:
                approved_amount = float(approved_amount)
            except (TypeError, ValueError):
                return fail("approved_amount is required for approve_reduced.", 400)
            if approved_amount < 1_000:
                return fail("approved_amount must be at least 1,000.", 400)
        else:
            approved_amount = None

        try:
            with database() as conn:
                target = conn.execute(
                    "SELECT id, assessed_by FROM assessments WHERE id = ?", (assessment_id,)
                ).fetchone()
                if not target:
                    return fail("Assessment not found.", 404)
                if target["assessed_by"] == g.user["id"]:
                    return fail("Maker-checker policy: the officer who assessed this application cannot review it.", 403)
                review_row = conn.execute(
                    """INSERT INTO manual_reviews (assessment_id, reviewer_id, decision, approved_amount, reason)
                       VALUES (?, ?, ?, ?, ?)
                       RETURNING id, assessment_id, reviewer_id, decision, approved_amount, reason, created_at""",
                    (assessment_id, g.user["id"], decision, approved_amount, reason),
                ).fetchone()
                audit(conn, "MANUAL_REVIEW_SUBMITTED", user_id=g.user["id"], resource_type="assessment",
                      resource_id=assessment_id, metadata={"decision": decision, "approved_amount": approved_amount})
        except IntegrityError:
            return fail("A manual review decision has already been recorded for this assessment.", 409)
        return ok(review=clean_row(review_row)), 201

    @app.post("/api/assessments/<int:assessment_id>/email/queue")
    @login_required("employee")
    def queue_assessment_email(assessment_id: int):
        with database() as conn:
            row = conn.execute(
                """SELECT a.id, c.email FROM assessments a
                   JOIN customers c ON c.id = a.customer_id
                   WHERE a.id = ?""",
                (assessment_id,),
            ).fetchone()
            if row is None:
                return fail("Assessment not found.", 404)
            outbox_id = enqueue_assessment_email(conn, assessment_id, row["email"])
            audit(conn, "ASSESSMENT_EMAIL_QUEUED", user_id=g.user["id"], resource_type="assessment",
                  resource_id=assessment_id, metadata={"outbox_id": outbox_id})
        return ok(message="Email queued for delivery.", outbox_id=outbox_id, status="pending"), 202

    @app.post("/api/assessments/<int:assessment_id>/email")
    @login_required("employee")
    def email_assessment(assessment_id: int):
        with database() as conn:
            row = conn.execute(
                """SELECT a.result_json, c.name, c.email
                   FROM assessments a JOIN customers c ON c.id = a.customer_id
                   WHERE a.id = ?""", (assessment_id,)).fetchone()
        if row is None or not row["result_json"]:
            return fail("Assessment not found.", 404)

        try:
            send_assessment_email(app.config, row["name"], row["email"], json.loads(row["result_json"]))
        except MailNotConfigured:
            return fail("E-mail is not set up on the server. Ask your administrator.", 503)
        except Exception:
            log.exception("Could not send e-mail for assessment %s", assessment_id)
            return fail("The e-mail could not be sent. Please try again later.", 502)

        with database() as conn:
            conn.execute("UPDATE assessments SET email_sent_at = CURRENT_TIMESTAMP WHERE id = ?",
                         (assessment_id,))
            audit(conn, "ASSESSMENT_EMAIL_SENT", user_id=g.user["id"], resource_type="assessment", resource_id=assessment_id)
        return ok(message="Assessment sent to the customer.")

    # ------------------------------------------------------------------
    # Dashboard summary and model / fairness report (employees)
    # ------------------------------------------------------------------
    @app.get("/api/assessments/summary")
    @login_required("employee")
    def assessments_summary():
        now = datetime.now(timezone.utc)
        # first day of the month, five months back (six calendar months in total)
        y, m = now.year, now.month - 5
        if m < 1:
            y, m = y - 1, m + 12
        first_month = datetime(y, m, 1, tzinfo=timezone.utc)
        since = min(first_month, now - timedelta(days=60)).strftime("%Y-%m-%d")

        with database() as conn:
            totals = conn.execute(
                "SELECT COUNT(*) AS total, AVG(risk_score) AS avg_score, AVG(probability_of_default) AS avg_pd, "
                "AVG(new_loan_amount) AS avg_loan FROM assessments").fetchone()
            bands = conn.execute(
                "SELECT risk_band AS name, COUNT(*) AS n FROM assessments GROUP BY risk_band").fetchall()
            actions = conn.execute(
                "SELECT recommendation AS name, COUNT(*) AS n FROM assessments GROUP BY recommendation").fetchall()
            window = conn.execute(
                "SELECT created_at, risk_band, recommendation, new_loan_amount FROM assessments "
                "WHERE created_at >= ?", (since,)).fetchall()
            recent = conn.execute(
                """SELECT a.id, c.name AS customer_name, a.risk_score, a.risk_band, a.recommendation, a.created_at
                   FROM assessments a JOIN customers c ON c.id = a.customer_id
                   ORDER BY a.created_at DESC, a.id DESC LIMIT 6""").fetchall()

        def when(row):
            return datetime.fromisoformat(iso_utc(row["created_at"]).rstrip("Z")).replace(tzinfo=timezone.utc)

        rows = [(when(r), r) for r in window]
        day = lambda offset: (now - timedelta(days=offset)).strftime("%Y-%m-%d")
        daily = {day(i): 0 for i in range(29, -1, -1)}
        months = []
        for i in range(5, -1, -1):
            yy, mm = now.year, now.month - i
            if mm < 1:
                yy, mm = yy - 1, mm + 12
            months.append((f"{yy}-{mm:02d}", datetime(yy, mm, 1).strftime("%b")))
        monthly = {key: 0 for key, _ in months}
        current, previous = [], []           # last 30 days vs the 30 days before
        for moment, r in rows:
            daily_key = moment.strftime("%Y-%m-%d")
            if daily_key in daily:
                daily[daily_key] += 1
            if moment.strftime("%Y-%m") in monthly:
                monthly[moment.strftime("%Y-%m")] += 1
            age = (now - moment).days
            (current if age < 30 else previous if age < 60 else []).append(r)

        def stats(group):
            return {
                "total": len(group),
                "approved": sum(1 for r in group if r["recommendation"] in ("approve", "approve_reduced")),
                "high_risk": sum(1 for r in group if r["risk_band"] in ("High", "Very High")),
                "avg_loan": (sum(float(r["new_loan_amount"] or 0) for r in group) / len(group)) if group else None,
            }

        def change(key):
            cur, prev = stats(current)[key], stats(previous)[key]
            return None if not prev or cur is None else round((cur - prev) / prev * 100, 1)

        by_action = {r["name"]: r["n"] for r in actions if r["name"]}
        by_band = {r["name"]: r["n"] for r in bands if r["name"]}
        return ok(summary={
            "total": totals["total"],
            "approved": by_action.get("approve", 0) + by_action.get("approve_reduced", 0),
            "high_risk": by_band.get("High", 0) + by_band.get("Very High", 0),
            "average_loan": round(float(totals["avg_loan"])) if totals["avg_loan"] is not None else None,
            "average_score": round(float(totals["avg_score"])) if totals["avg_score"] is not None else None,
            "average_pd": round(float(totals["avg_pd"]), 1) if totals["avg_pd"] is not None else None,
            "changes_vs_previous_30_days": {k: change(k) for k in ("total", "approved", "high_risk", "avg_loan")},
            "by_band": by_band,
            "by_recommendation": by_action,
            "monthly": [{"month": k, "label": label, "count": monthly[k]} for k, label in months],
            "daily": [{"day": d, "count": c} for d, c in daily.items()],
            "recent": [clean_row(r) for r in recent],
        })

    @app.get("/api/assessments/export.csv")
    @login_required("employee")
    def export_assessments():
        with database() as conn:
            rows = conn.execute(
                """SELECT a.id, a.created_at, c.name AS customer_name, c.email AS customer_email,
                          u.name AS assessed_by, a.cibil_score, a.monthly_income, a.new_loan_amount,
                          a.loan_duration_months, a.risk_score, a.good_credit_probability,
                          a.probability_of_default, a.risk_band, a.recommendation, a.decision,
                          a.model_name, a.model_version
                   FROM assessments a JOIN customers c ON c.id = a.customer_id
                   LEFT JOIN users u ON u.id = a.assessed_by
                   ORDER BY a.created_at DESC, a.id DESC LIMIT ?""",
                (CSV_EXPORT_LIMIT + 1,),
            ).fetchall()

        truncated = len(rows) > CSV_EXPORT_LIMIT
        rows = rows[:CSV_EXPORT_LIMIT]

        def safe(value):  # stop spreadsheet programs from executing formulas (= + - @ \t \r)
            text = "" if value is None else str(value)
            return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["reference", "created_at_utc", "customer", "email", "assessed_by", "cibil_score",
                         "monthly_income", "loan_amount", "loan_months", "score_300_900",
                         "good_credit_probability_pct", "probability_of_default_pct", "risk_band",
                         "recommendation", "model_decision", "model", "model_version"])
        for r in rows:
            r = clean_row(r)
            writer.writerow([f"CL-{10000 + r['id']}", r["created_at"], *(safe(r[k]) for k in (
                "customer_name", "customer_email", "assessed_by", "cibil_score", "monthly_income",
                "new_loan_amount", "loan_duration_months", "risk_score", "good_credit_probability",
                "probability_of_default", "risk_band", "recommendation", "decision", "model_name",
                "model_version"))])
        with database() as conn:
            audit(conn, "ASSESSMENT_EXPORTED", user_id=g.user["id"], resource_type="assessment",
                  metadata={"rows": len(rows), "truncated": truncated})
        headers = {"Content-Disposition": "attachment; filename=creditlens-assessments.csv"}
        if truncated:
            headers["X-Export-Truncated"] = "true"
        return Response(out.getvalue(), mimetype="text/csv", headers=headers)

    # ------------------------------------------------------------------
    # Audit logs (employees)
    # ------------------------------------------------------------------
    @app.get("/api/audit-logs")
    @login_required("employee")
    def list_audit_logs():
        try:
            limit = min(max(int(request.args.get("limit", 50)), 1), 200)
            offset = max(int(request.args.get("offset", 0)), 0)
        except ValueError:
            return fail("limit and offset must be whole numbers.")
        action = request.args.get("action", "").strip().upper()
        where, params = ("WHERE l.action = ?", [action]) if action else ("", [])
        with database() as conn:
            total = conn.execute(f"SELECT COUNT(*) AS n FROM audit_logs l {where}", params).fetchone()["n"]
            rows = conn.execute(
                f"""SELECT l.id, l.user_id, u.username, l.action, l.resource_type, l.resource_id,
                           l.request_id, l.ip_address, l.metadata_json, l.created_at
                    FROM audit_logs l
                    LEFT JOIN users u ON u.id = l.user_id
                    {where}
                    ORDER BY l.created_at DESC, l.id DESC
                    LIMIT ? OFFSET ?""",
                [*params, limit, offset],
            ).fetchall()
        items = []
        for r in rows:
            item = clean_row(r)
            raw_meta = item.pop("metadata_json", None)
            item["metadata"] = json.loads(raw_meta) if raw_meta else None
            items.append(item)
        return ok(logs=items, total=total, limit=limit, offset=offset)

    @app.get("/api/report")
    @login_required("employee")
    def model_report():
        """Model comparison, thresholds and fairness audit, read from backend/reports/."""
        def read(name):
            path = REPORTS_DIR / name
            return json.loads(path.read_text()) if path.exists() else None

        metrics, fairness, spark = read("metrics.json"), read("fairness_report.json"), read("spark_report.json")
        comparison = []
        if metrics:
            champion = metrics["metadata"]["model_name"]
            for name, cv in metrics["cv_comparison"].items():
                test = metrics["test_results"][name]
                comparison.append({
                    "name": name, "champion": name == champion,
                    "cv_auc": cv["cv_roc_auc_mean"], "cv_auc_std": cv["cv_roc_auc_std"],
                    "cv_ks": cv["cv_ks"], "cv_brier": cv["cv_brier"],
                    "test_auc": test["roc_auc"], "test_accuracy": test["accuracy"],
                })
        return ok(
            model=model.info(),
            selection_reason=metrics["metadata"]["selection_reason"] if metrics else None,
            comparison=comparison,
            thresholds=metrics["threshold_analysis"] if metrics else [],
            original_baseline=metrics["original_baseline"] if metrics else None,
            test_metrics=metrics["metadata"]["test_metrics"] if metrics else None,
            fairness=fairness,
            spark=spark,
        )

    @app.get("/api/monitoring/drift")
    @login_required("employee")
    def score_drift():
        baseline = load_baseline_scores(REPORTS_DIR / "test_predictions.csv")
        with database() as conn:
            rows = conn.execute(
                "SELECT risk_score FROM assessments WHERE risk_score IS NOT NULL ORDER BY created_at DESC LIMIT 5000"
            ).fetchall()
        live = [float(r["risk_score"]) for r in rows]
        return ok(drift=evaluate_score_drift(baseline, live))

    return app


if __name__ == "__main__":
    try:
        application = create_app()
    except ModelNotAvailable as exc:
        raise SystemExit(f"\n{exc}\n")
    application.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
