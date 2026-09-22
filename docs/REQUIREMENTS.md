# Requirements coverage

Traceability from the **Abstract Proforma** (Engineering Capstone Project – I, CSE-3, A.Y. 2026-27) and the
project card (DSCI-14) to what is built. "Where to see it" points at the running app or the code.

**Project:** Credit-Risk Scorecard with Explainability and Fairness · **Domain:** Data Science and Big Data Analytics · **Sector:** BFSI

## From the abstract

| # | Requirement in the abstract | How it is met | Where to see it |
|---|---|---|---|
| 1 | Predict whether an applicant is **low-risk or high-risk** | Logistic-regression scorecard picked from 5 tuned models; 300–900 score, probability of default, five risk bands | Result page → score gauge and *Risk level*; `backend/ml/train.py` |
| 2 | Use details such as **income, loan amount, credit history and other financial information** | 21 inputs: income, employment, CIBIL score, payment history, defaults, EMIs, utilization, balances, loan amount and term, verification, collateral, plus 9 engineered ratios | *New assessment* form; `backend/ml/features.py` |
| 3 | Use **machine learning** to analyse the data | Logistic Regression, Random Forest, XGBoost, LightGBM and an ensemble, tuned and compared by cross-validation | *Reports* → Model comparison; `reports/MODEL_CARD.md` |
| 4 | Provide **the reason for the result** so the decision is easy to understand | SHAP values turned into plain-language sentences with the applicant's own numbers, plus advice and "what could raise the score" | Result page → *Why this result*, *How to improve* |
| 5 | **Check whether the model is fair** for different groups of customers | Sex and age are not model inputs. Audit of approval rate, error rates and disparate impact by sex and age group, plus a hidden-proxy test | *Fairness* page; `python -m ml.fairness` |
| 6 | A **simple dashboard** showing **risk level, loan recommendation and the reason** | Result page shows risk level, a clear recommendation (Approve / Approve lower amount / Manual review / Decline) with the largest affordable loan, and the reasons. Dashboard summarises all assessments | Employee *Dashboard*, *Credit assessment*, *Predictions*, *Explainability*; Customer *Credit check* |
| 7 | Make loan decisions **more accurate, transparent and reliable** | Test AUC 0.968; explanations and audit for transparency; 58 automated tests, input validation and access control for reliability | `backend/tests/`, model card |

## From the project card

| Requirement | Status | Notes |
|---|---|---|
| **Python** | Done | Flask API and the whole ML pipeline |
| **SQL / PostgreSQL** | Done | Set `DATABASE_URL` to use PostgreSQL. SQLite is the zero-setup default. The full test suite and a browser run both pass on PostgreSQL 16. `docker-compose.yml` starts one. |
| **Apache Spark** | Done | `python -m ml.spark_pipeline`: data-quality checks, feature engineering that matches the API exactly, group statistics, and a Spark MLlib logistic regression on the same split (AUC 0.9678 vs 0.9679 for scikit-learn). Output shown on the *Reports* page. |
| **Dataset: Home Credit Default Risk (Kaggle)** | Partly | The repository uses a synthetic, Home-Credit-style data set (8,000 customers) so it runs offline. The pipeline reads one CSV with the columns listed in `backend/ml/features.py`. To use the real data, map its columns to those names and replace the CSV, then re-run `ml.train`, `ml.fairness` and `ml.spark_pipeline`. |

## Loan recommendation rules

| Recommendation | When |
|---|---|
| Approve | Chance of good credit ≥ 65% and all EMIs stay within 45% of income |
| Approve lower amount | Chance ≥ 65%, but the loan is too large. The largest affordable amount is shown |
| Manual review | Chance between 40% and 65%, or strong credit that cannot be made affordable |
| Decline | Chance below 40% |

EMI uses a 11% yearly rate as an assumption. All thresholds are constants at the top of `backend/ml/scorecard.py`.

## Honest limits
* The data is synthetic and almost linear, so simple models match complex ones and "probability of default" is not a real-world rate.
* Fairness results on synthetic data do not prove fairness on a real portfolio.
* Customers type their own verification flags in the self-check, so it is an estimate only.
