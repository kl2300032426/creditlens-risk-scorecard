"""
SHAP explanations for a fitted CreditLens pipeline.

* Linear models  -> shap.LinearExplainer (exact)
* Tree models    -> shap.TreeExplainer   (exact)

All SHAP values are in log-odds of GOOD credit: positive pushes the customer
towards approval, negative pushes towards rejection. Columns are summed into
business-level groups (e.g. income + log_income -> "income"), which is exact
because SHAP values are additive.

Run a demo from the backend folder:   python -m ml.explain
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import shap
from sklearn.linear_model import LogisticRegression

from ml.features import group_of


class Explainer:
    def __init__(self, pipeline, background_raw: pd.DataFrame):
        self.pipeline = pipeline
        self.model = pipeline.named_steps["model"]
        self._transform = pipeline[:-1]
        self.feature_names = list(pipeline.named_steps["prep"].get_feature_names_out())

        background = self._transform.transform(background_raw)
        if isinstance(self.model, LogisticRegression):
            self._explainer = shap.LinearExplainer(self.model, np.asarray(background))
        else:
            self._explainer = shap.TreeExplainer(self.model)

    def _values(self, matrix) -> tuple[np.ndarray, float]:
        values = self._explainer.shap_values(matrix)
        if isinstance(values, list):          # older SHAP / random forest
            values = values[1]
        values = np.asarray(values)
        if values.ndim == 3:                  # (n, features, classes)
            values = values[:, :, 1]
        base = self._explainer.expected_value
        base = float(np.ravel(base)[-1])
        return values, base

    def explain(self, raw_row: pd.DataFrame) -> dict:
        """Return per-group contributions for a single customer (1-row frame)."""
        matrix = np.asarray(self._transform.transform(raw_row))
        values, base = self._values(matrix)
        row = values[0]

        groups: dict[str, float] = {}
        for name, value in zip(self.feature_names, row):
            key = group_of(name)
            groups[key] = groups.get(key, 0.0) + float(value)

        contributions = [
            {
                "group": g,
                "impact": round(v, 4),
                "direction": "reduces_risk" if v > 0 else "increases_risk",
            }
            for g, v in groups.items()
        ]
        contributions.sort(key=lambda c: abs(c["impact"]), reverse=True)
        return {"base_value": round(base, 4), "contributions": contributions}

    def global_importance(self, raw_frame: pd.DataFrame) -> pd.Series:
        """Mean |SHAP| per business group over many customers."""
        matrix = np.asarray(self._transform.transform(raw_frame))
        values, _ = self._values(matrix)
        frame = pd.DataFrame(np.abs(values), columns=self.feature_names)
        grouped = frame.T.groupby([group_of(c) for c in frame.columns]).sum().T
        return grouped.mean().sort_values(ascending=False)


if __name__ == "__main__":
    import joblib

    from ml.scorecard import risk_band, to_score
    from paths import MODEL_PATH

    artifact = joblib.load(MODEL_PATH)
    pipeline = artifact["pipeline"]
    explainer = Explainer(pipeline, artifact["background"])

    sample = pd.DataFrame([{
        "employment_years": 6, "monthly_income": 60000, "cibil_score": 720,
        "past_loans": 3, "on_time_payments": 55, "late_payments": 3, "defaults": 0,
        "existing_loans": 1, "existing_emi": 8000, "credit_utilization": 0.30,
        "dti_ratio": 0.25, "bank_balance": 250000, "savings_balance": 100000,
        "new_loan_amount": 300000, "loan_duration_months": 36,
        "identity_verified": 1, "address_verified": 1, "employment_verified": 1,
        "background_verified": 1, "collateral_available": 1,
        "employment_type": "salaried", "loan_purpose": "home",
    }])
    p_good = float(pipeline.predict_proba(sample)[0, 1])
    print(f"Model            : {artifact['metadata']['model_name']}")
    print(f"P(good credit)   : {p_good:.1%}")
    print(f"CreditLens score: {to_score(p_good)}  |  band: {risk_band(1 - p_good)}\n")
    result = explainer.explain(sample)
    print(pd.DataFrame(result["contributions"]).head(10).to_string(index=False))
