"""
Feature definitions shared by training, evaluation, explanation and the API.

Keeping everything in one place guarantees that the model sees exactly the
same columns at training time and at prediction time.

Target convention (IMPORTANT)
-----------------------------
The dataset column ``credit_risk`` is named confusingly:

    credit_risk = 1  ->  GOOD credit (customer repays)
    credit_risk = 0  ->  POOR credit (customer is likely to default)

In this project "probability of default" (PD) is therefore ``1 - P(class 1)``.

Protected attributes
--------------------
``sex`` and ``age`` are NOT model inputs. They carry no predictive signal in
this data set (age correlation with the target is -0.003, sex is 0.000) and
using them would create legal and fairness risk. They are kept only so that
``ml/fairness.py`` can audit the model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

TARGET = "credit_risk"          # 1 = good credit, 0 = poor credit
ID_COLUMN = "customer_id"
PROTECTED_COLUMNS = ["sex", "age"]  # audit only, never used for scoring

RAW_NUMERIC = [
    "employment_years",
    "monthly_income",
    "cibil_score",
    "past_loans",
    "on_time_payments",
    "late_payments",
    "defaults",
    "existing_loans",
    "existing_emi",
    "credit_utilization",
    "dti_ratio",
    "bank_balance",
    "savings_balance",
    "new_loan_amount",
    "loan_duration_months",
    "identity_verified",
    "address_verified",
    "employment_verified",
    "background_verified",
    "collateral_available",
]
CATEGORICAL = ["employment_type", "loan_purpose"]

# Columns the API / pipeline must be given (raw, before feature engineering).
MODEL_INPUT_COLUMNS = RAW_NUMERIC + CATEGORICAL

ENGINEERED = [
    "log_income",
    "loan_to_income",
    "new_emi_to_income",
    "total_emi_to_income",
    "late_ratio",
    "savings_months",
    "balance_months",
    "employment_years_missing",
    "savings_balance_missing",
]
MODEL_NUMERIC = RAW_NUMERIC + ENGINEERED

_RATIO_CAP = 20.0


def compute_emi_series(amount: pd.Series, months: pd.Series, annual_rate: float = 0.0) -> pd.Series:
    """Vectorized reducing-balance EMI (matches ml.scorecard.emi_for).

    NOTE: Default ``annual_rate=0.0`` preserves parity with the currently shipped
    model artifact (v2026.09.21-f67b27) and Spark feature parity check. When
    retraining the next model version, switch both ml/features.py and
    ml/spark_pipeline.py together to ASSUMED_ANNUAL_RATE (0.11).
    """
    m = months.clip(lower=1).astype(float)
    amt = amount.astype(float)
    r = annual_rate / 12.0
    if r == 0.0:
        return amt / m
    factor = (1.0 + r) ** m
    return amt * r * factor / (factor - 1.0)


def add_engineered_features(X: pd.DataFrame, annual_rate: float = 0.0) -> pd.DataFrame:
    """Add affordability and behaviour ratios. Pure function, safe to pickle."""
    d = X.copy()
    income = d["monthly_income"].clip(lower=1.0)

    new_emi = compute_emi_series(d["new_loan_amount"], d["loan_duration_months"], annual_rate=annual_rate)

    d["log_income"] = np.log1p(d["monthly_income"].clip(lower=0))
    d["loan_to_income"] = (d["new_loan_amount"] / (income * 12)).clip(upper=_RATIO_CAP)
    d["new_emi_to_income"] = (new_emi / income).clip(upper=_RATIO_CAP)
    d["total_emi_to_income"] = ((d["existing_emi"] + new_emi) / income).clip(upper=_RATIO_CAP)
    d["late_ratio"] = d["late_payments"] / (d["late_payments"] + d["on_time_payments"] + 1)
    d["savings_months"] = (d["savings_balance"] / income).clip(upper=_RATIO_CAP * 5)
    d["balance_months"] = (d["bank_balance"] / income).clip(upper=_RATIO_CAP * 5)
    d["employment_years_missing"] = d["employment_years"].isna().astype(int)
    d["savings_balance_missing"] = d["savings_balance"].isna().astype(int)
    return d


def _preprocessor(scale: bool) -> ColumnTransformer:
    numeric_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        numeric_steps.append(("scale", StandardScaler()))
    return ColumnTransformer(
        [
            ("num", Pipeline(numeric_steps), MODEL_NUMERIC),
            (
                "cat",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                CATEGORICAL,
            ),
        ],
        verbose_feature_names_out=False,
    )


def make_pipeline(estimator, scale: bool = True) -> Pipeline:
    """raw DataFrame -> feature engineering -> preprocessing -> estimator."""
    return Pipeline(
        [
            ("features", FunctionTransformer(add_engineered_features, validate=False)),
            ("prep", _preprocessor(scale)),
            ("model", estimator),
        ]
    )


def transformed_feature_names() -> list[str]:
    """Column order produced by the preprocessor (numeric first, then one-hot)."""
    from ml.data import CATEGORY_LEVELS  # local import to avoid a cycle

    names = list(MODEL_NUMERIC)
    for col in CATEGORICAL:
        names += [f"{col}_{level}" for level in CATEGORY_LEVELS[col]]
    return names


# Direction the score should move when a feature increases. Used as monotone
# constraints for the gradient-boosting models so they cannot learn nonsense
# such as "more late payments is better". 0 = unconstrained.
MONOTONE_DIRECTION = {
    "cibil_score": 1,
    "log_income": 1,
    "monthly_income": 1,
    "employment_years": 1,
    "late_payments": -1,
    "late_ratio": -1,
    "defaults": -1,
    "credit_utilization": -1,
    "dti_ratio": -1,
    "existing_loans": -1,
    "total_emi_to_income": -1,
    "new_emi_to_income": -1,
    "loan_to_income": -1,
    "savings_months": 1,
}

# Business grouping used to present SHAP values to humans. SHAP values are
# additive, so summing the columns of one group is exact.
FEATURE_GROUPS = {
    "cibil_score": ["cibil_score"],
    "income": ["monthly_income", "log_income"],
    "employment_years": ["employment_years", "employment_years_missing"],
    "employment_type": ["employment_type_"],
    "past_loans": ["past_loans"],
    "on_time_payments": ["on_time_payments"],
    "late_payments": ["late_payments", "late_ratio"],
    "defaults": ["defaults"],
    "existing_loans": ["existing_loans"],
    "existing_emi": ["existing_emi"],
    "credit_utilization": ["credit_utilization"],
    "dti_ratio": ["dti_ratio"],
    "bank_balance": ["bank_balance", "balance_months"],
    "savings_balance": ["savings_balance", "savings_months", "savings_balance_missing"],
    "loan_size": ["new_loan_amount", "loan_to_income"],
    "loan_affordability": ["loan_duration_months", "new_emi_to_income", "total_emi_to_income"],
    "loan_purpose": ["loan_purpose_"],
    "verification": [
        "identity_verified",
        "address_verified",
        "employment_verified",
        "background_verified",
    ],
    "collateral": ["collateral_available"],
}


def group_of(feature_name: str) -> str:
    """Return the business group for a transformed feature column."""
    for group, members in FEATURE_GROUPS.items():
        for member in members:
            if feature_name == member or (member.endswith("_") and feature_name.startswith(member)):
                return group
    return feature_name
