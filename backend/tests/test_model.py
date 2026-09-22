import numpy as np
import pandas as pd

from ml.features import MODEL_INPUT_COLUMNS, add_engineered_features
from ml.scorecard import risk_band, to_score
from schemas import validate_assessment
from tests.conftest import GOOD_CUSTOMER


def test_score_scale_is_monotonic_and_bounded():
    probs = np.linspace(0.001, 0.999, 200)
    scores = [to_score(p) for p in probs]
    assert scores == sorted(scores) and min(scores) >= 300 and max(scores) <= 900
    assert to_score(0.5) == 600


def test_every_score_50_points_doubles_the_odds():
    p1, p2 = 0.5, 2 / 3  # odds 1 -> odds 2
    assert abs((to_score(p2) - to_score(p1)) - 50) <= 1


def test_risk_bands_cover_the_range():
    assert risk_band(0.05) == "Very Low" and risk_band(0.6) == "High" and risk_band(0.99) == "Very High"


def test_engineered_features_are_finite_even_with_extreme_input():
    row = {c: 0 for c in MODEL_INPUT_COLUMNS}
    row.update({"employment_type": "salaried", "loan_purpose": "home",
                "monthly_income": 0, "loan_duration_months": 0, "new_loan_amount": 1e9,
                "employment_years": np.nan, "savings_balance": np.nan})
    out = add_engineered_features(pd.DataFrame([row]))
    numeric = out.select_dtypes("number").drop(columns=["employment_years", "savings_balance", "savings_months"])
    assert np.isfinite(numeric.to_numpy()).all()
    assert out.loc[0, "employment_years_missing"] == 1


def test_model_never_sees_protected_attributes(app):
    model = app.extensions["model_service"]
    assert "sex" not in MODEL_INPUT_COLUMNS and "age" not in MODEL_INPUT_COLUMNS
    assert set(model.metadata["excluded_protected_attributes"]) == {"sex", "age"}


def test_model_handles_missing_optional_history(app):
    model = app.extensions["model_service"]
    frame = pd.DataFrame([{c: GOOD_CUSTOMER[c] for c in MODEL_INPUT_COLUMNS}])
    frame.loc[0, ["employment_years", "savings_balance"]] = np.nan
    p = model.pipeline.predict_proba(frame)[0, 1]
    assert 0 <= p <= 1


def test_validation_accepts_numeric_strings_from_forms():
    clean = validate_assessment({**GOOD_CUSTOMER, "age": "34", "monthly_income": "95000"})
    assert clean["age"] == 34 and clean["monthly_income"] == 95000.0
