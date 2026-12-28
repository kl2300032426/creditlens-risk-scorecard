# CreditLens – Credit-Risk Scorecard with Explainability and Fairness

Engineering Capstone Project · Domain: Data Science and Big Data Analytics · Sector: BFSI

A credit-risk scorecard that predicts whether a loan applicant is low or high risk, **explains the reason in plain language**, **recommends what to do with the loan**, and **audits the model for fairness**. It has an employee portal, a private customer self-check, a REST API, a PostgreSQL/SQLite database, a reproducible ML pipeline and an Apache Spark pipeline.

> **Data notice:** the data set is synthetic. Use this project to learn and demonstrate. Do not use it for real lending decisions.

| Dashboard (dark) | Prediction |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Prediction](docs/screenshots/prediction.png) |

| Explainability | Fairness |
|---|---|
| ![Explainability](docs/screenshots/explainability.png) | ![Fairness](docs/screenshots/fairness.png) |

More: [landing](docs/screenshots/landing.png) · [employee login](docs/screenshots/login.png) · [predictions list](docs/screenshots/predictions.png) · [reports](docs/screenshots/reports.png) · [light theme](docs/screenshots/dashboard-light.png) · [phone](docs/screenshots/mobile-dashboard.png)

## What it does

* **Predicts risk** on a 300–900 scale with a risk band (Very Low → Very High) and a probability of default.
* **Recommends an action:** Approve, Approve a lower amount (with the largest affordable loan), Manual review, or Decline.
* **Explains every result** with SHAP, written with the applicant's own numbers, plus advice and "what could raise the score".
* **Audits fairness** by sex and age group. Neither is a model input, and a proxy test checks that other inputs do not stand in for them.
* **Employee portal** (dark theme with a sidebar, light theme optional): Dashboard, Credit assessment, Predictions, Explainability, Fairness, Reports (CSV export and print), Settings (profile, theme, change password). Top bar with search and notifications.
* **Customer portal:** a private self-check that stores nothing.

The requirement-by-requirement checklist against the project abstract is in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md). System, component, sequence, and deployment diagrams are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Model results

Five models are tuned and compared with cross-validation on the training data. The test set is used once, for the winner.

| Model | CV AUC | Test AUC |
|---|---|---|
| **Logistic Regression (champion)** | 0.9635 | 0.9679 |
| XGBoost (tuned, monotone) | 0.9623 | 0.9683 |
| LightGBM (tuned, monotone) | 0.9610 | 0.9665 |
| Random Forest (tuned) | 0.9448 | 0.9541 |
| Ensemble (LR + LightGBM), benchmark only | 0.9642 | 0.9691 |
| *Original project XGBoost* | – | *0.9649* |

Champion test accuracy: **0.897** (original 0.889). A simple model wins because the data is almost linear. When models tie, the one that can be explained exactly is chosen. An independent **Spark MLlib** logistic regression on the same split reaches AUC 0.9678, and its features match the API's features exactly. Details: `backend/reports/MODEL_CARD.md`.

## Quick start

You need Python 3.10+ and Node 20.19+ (or 22+).

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then edit it (see below)
python -m ml.train                   # ~3 minutes; creates models/credit_risk_model.pkl
python app.py                        # http://127.0.0.1:5000
```

A trained model is included, but run `python -m ml.train` once on your machine: the saved model is tied to your scikit-learn version, and the API tells you if it does not match.

| `.env` setting | Purpose |
|---|---|
| `SECRET_KEY` | Signs login tokens. Generate: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `EMPLOYEE_INVITE_CODE` | Optional. Empty = anyone can register as an employee (default). Set a code to require it. |
| `DATABASE_URL` | Optional. `postgresql://user:pass@host:5432/db` for PostgreSQL. Empty = SQLite file. |
| `CORS_ORIGINS` | Frontend addresses allowed to call the API. |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | Optional. Gmail needs an [App Password](https://support.google.com/accounts/answer/185833). |

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

### 3. Try it

Fastest way to get a working employee login and a full dashboard:

```bash
cd backend
python manage.py seed-demo --assessments 60
```

Then sign in as **Employee ID `BANK1001`**, password **`Demo@12345`** (customer: `demo.customer` / `Demo@12345`). Or create your own:

1. Choose **Employee portal → Create an account** and sign in. No invite code is needed unless you set `EMPLOYEE_INVITE_CODE` in `backend/.env`.
2. Open **New assessment** and use one of the three example buttons, then **Assess and save**.
3. Look at **Dashboard**, **Predictions** (click a row), **Explainability**, **Fairness** and **Reports**.
4. Log out, register as a customer and try the private self-check.

### PostgreSQL (optional)

```bash
docker compose up -d                 # starts PostgreSQL 16
# in backend/.env:
# DATABASE_URL=postgresql://creditguard:creditguard@localhost:5432/creditguard
```

Tables are created automatically. To run the tests on PostgreSQL: `TEST_DATABASE_URL=postgresql://... python -m pytest`.

### Apache Spark (optional)

```bash
pip install -r requirements-spark.txt   # needs Java 11+
python -m ml.spark_pipeline
```

Runs data-quality checks, Spark feature engineering (verified identical to the pandas features), group statistics and a Spark MLlib model, and writes `reports/spark_report.json` (shown on the *Model & fairness* page).


## Employee login troubleshooting

The login page shows a status light. If it says **Server connected**, the backend is fine.

| What you see | What to do |
|---|---|
| "Server not reachable" / "Cannot connect to the backend" | Start the backend: `cd backend && python app.py`. Another program may be using port 5000 (macOS AirPlay does): set `PORT=5001` in `backend/.env` and `VITE_API_URL=http://127.0.0.1:5001` in `frontend/.env`. |
| "The employee invite code is not correct" | Your bank has set `EMPLOYEE_INVITE_CODE` in `backend/.env`. Ask an administrator for the current code, leave the field blank to remove the requirement, or create an account directly with `python manage.py create-employee`. |
| "Invalid Employee ID or password" | The ID is **not** case sensitive, the password is. Forgot it? `python manage.py reset-password --username <username>` |
| "Too many failed attempts" | Wait 10 minutes, or restart the backend. |
| Logged out unexpectedly | Only happens if the server cannot keep its secret key. It is stored in `backend/.secret_key` (or set `SECRET_KEY`). |
| Frontend on a different port | Any `localhost` port works in development. In production set `CORS_ALLOW_LOCALHOST=false` and `CORS_ORIGINS=https://your-site`. |

## Commands (from `backend/`)

| Task | Command |
|---|---|
| Train and compare models | `python -m ml.train` (`--n-iter 20` for a wider search) |
| Fairness audit | `python -m ml.fairness` |
| Spark pipeline | `python -m ml.spark_pipeline` |
| Build the model card | `python -m ml.model_card` |
| Data-quality report | `python -m ml.inspect_data` |
| Explain a sample customer | `python -m ml.explain` |
| Create an employee / reset a password | `python manage.py create-employee` · `python manage.py reset-password --username X` |
| Demo accounts and sample history | `python manage.py seed-demo --assessments 60` |
| Run the tests | `python -m pytest` |
| Browser end-to-end test | see `scripts/e2e_smoke.py` |
| Production server | `gunicorn "app:create_app()"` |

## API

All endpoints are under `/api`. Send `Authorization: Bearer <token>` (from login).

| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/health` | public | Status and model name |
| POST | `/auth/signup`, `/auth/login` | public | Register (employees need `invite_code`) / get a token |
| GET | `/auth/me` | any | Current user |
| POST | `/assessments` | employee | Score and **store** an assessment |
| GET | `/assessments?q=&recommendation=&limit=&offset=` | employee | Search the history |
| GET | `/assessments/summary` | employee | Totals, changes vs last month, risk levels, 6-month and 30-day activity |
| GET | `/assessments/export.csv` | employee | Download the history as CSV |
| POST | `/auth/password` | any | Change your password |
| GET | `/assessments/<id>` | employee | Full stored result |
| POST | `/assessments/<id>/email` | employee | E-mail the stored result to the customer |
| POST | `/self-assessment` | any | Score only, **nothing stored** |
| GET | `/model`, `/report` | any / employee | Model info / comparison, thresholds, fairness, Spark report |

## Project structure

```
backend/
  app.py            API routes (app factory)          scoring.py       model, explanation, what-if
  config.py         settings from environment         explanations.py  plain-language reasons and advice
  database.py       SQLite + PostgreSQL               security.py      hashing, tokens, roles, lockout
  schemas.py        input validation                  mailer.py        e-mail
  ml/
    features.py     feature engineering (shared by training and API)
    train.py        tune, compare, select, evaluate, save
    scorecard.py    300–900 score, risk bands, loan recommendation
    fairness.py     fairness and proxy audit           explain.py   SHAP
    spark_pipeline.py  Apache Spark pipeline           metrics.py, plots.py, data.py, model_card.py
  tests/            58 tests (run on SQLite and PostgreSQL)
  manage.py         create-employee, reset-password, list-users, seed-demo
  reports/          metrics, charts, model card, fairness and Spark reports
frontend/src/
  api.js, RequireRole.jsx, index.css (dark/light tokens), App.css
  components/       AppShell (sidebar + top bar), PredictionView, ExplainView, AssessmentForm, Ring, AreaChart, Donut, ...
  pages/            Welcome, Approach, Login, Signup, EmployeeDashboard/Assess/Predictions, PredictionDetail,
                    Explainability, Fairness, Reports, Settings, CustomerCheck
docs/               REQUIREMENTS.md, screenshots/
scripts/e2e_smoke.py   real-browser test (Playwright)
```

## Security notes

Salted scrypt password hashing (old SHA-256 accounts upgrade on next login) · signed tokens with role checks on every data endpoint · optional employee invite code · login lockout · e-mail sends the **stored** result to the **stored** address · no debug mode by default, no error details leaked · CORS limited to your frontend · all input validated.

## Known limits

* Synthetic data with a 50/50 class split. Probabilities are not real default rates.
* Customers type their own verification flags in the self-check, so treat it as an estimate.
* Login throttling is in memory (8 tries, 10 minutes), so it suits a single server process.
* The 0–100 "risk score" on screen is the chance of good credit (higher is safer). The 300–900 scorecard score is shown beside it.
* Retrain and re-audit on real data before any real use.
