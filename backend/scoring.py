"""Loads the trained model once and turns one customer record into a full result."""

from __future__ import annotations

import hmac
import logging
from pathlib import Path

import joblib
import pandas as pd
import sklearn

from explanations import build_advice, build_explanations
from ml.adverse_action import build_adverse_action_codes
from ml.explain import Explainer
from ml.features import MODEL_INPUT_COLUMNS
from ml.scorecard import DEFAULT_THRESHOLD, recommend, risk_band, scorecard_info, to_score
from security import file_sha256

log = logging.getLogger("creditguard")

DISCLAIMER = (
    "This result is decision support from a statistical model trained on synthetic data. "
    "It is not a guarantee of approval or rejection."
)


def _shown(p: float) -> float:
    """Percent for display. A statistical model is never 100% sure, so cap at 0.1-99.9."""
    return round(min(max(p * 100, 0.1), 99.9), 2)


class ModelNotAvailable(RuntimeError):
    pass


class ModelService:
    def __init__(self, path: Path, expected_sha256: str = "", require_checksum: bool = False):
        path = Path(path)
        if not path.exists():
            raise ModelNotAvailable(
                f"Model file not found at {path}. Train it first:  python -m ml.train"
            )
        expected = (expected_sha256 or "").strip().lower()
        sidecar = Path(f"{path}.sha256")
        if not expected and sidecar.exists():
            expected = sidecar.read_text(encoding="utf-8").strip().split()[0].lower()
        if expected:
            actual = file_sha256(path)
            if not hmac.compare_digest(actual, expected):
                raise ModelNotAvailable(
                    f"Model integrity check failed for {path} "
                    f"(expected SHA-256 {expected[:12]}..., got {actual[:12]}...)."
                )
        elif require_checksum:
            raise ModelNotAvailable(
                f"Model checksum is required in production (set MODEL_SHA256 or provide {sidecar.name})."
            )
        try:
            artifact = joblib.load(path)
        except Exception as exc:  # typically a scikit-learn version mismatch
            raise ModelNotAvailable(
                f"Could not load the model ({exc}). Retrain it with your installed "
                f"libraries:  python -m ml.train"
            ) from exc

        self.pipeline = artifact["pipeline"]
        self.metadata = artifact["metadata"]
        self.threshold = self.metadata.get("threshold", DEFAULT_THRESHOLD)
        self.explainer = Explainer(self.pipeline, artifact["background"])

        trained_with = str(self.metadata.get("sklearn_version", ""))
        if trained_with.split(".")[:2] != sklearn.__version__.split(".")[:2]:
            log.warning(
                "Model was trained with scikit-learn %s but %s is installed. "
                "Retrain with `python -m ml.train` if you see errors.",
                trained_with, sklearn.__version__,
            )

    # ------------------------------------------------------------------
    @property
    def name(self) -> str:
        return self.metadata["model_name"]

    @property
    def version(self) -> str:
        return self.metadata["model_version"]

    def info(self) -> dict:
        m = self.metadata.get("test_metrics", {})
        return {
            "model_name": self.name,
            "model_version": self.version,
            "trained_at": self.metadata.get("trained_at"),
            "threshold": self.threshold,
            "scorecard": scorecard_info(),
            "test_metrics": {k: round(m[k], 4) for k in ("roc_auc", "gini", "ks", "accuracy", "brier") if k in m},
            "protected_attributes_excluded": self.metadata.get("excluded_protected_attributes", []),
        }

    def _frame(self, clean: dict) -> pd.DataFrame:
        return pd.DataFrame([{c: clean[c] for c in MODEL_INPUT_COLUMNS}])

    def _p_good(self, clean: dict) -> float:
        return float(self.pipeline.predict_proba(self._frame(clean))[0, 1])

    # ------------------------------------------------------------------
    def assess(self, clean: dict) -> dict:
        frame = self._frame(clean)
        p_good = float(self.pipeline.predict_proba(frame)[0, 1])
        p_default = 1 - p_good
        score = to_score(p_good)
        approved = p_good >= self.threshold

        explained = self.explainer.explain(frame)
        contributions = explained["contributions"]
        recommendation = recommend(
            p_good, clean["monthly_income"], clean["existing_emi"],
            clean["new_loan_amount"], clean["loan_duration_months"],
        )

        return {
            "decision": "GOOD CREDIT" if approved else "POOR CREDIT",
            "risk_label": "LOWER RISK" if approved else "HIGHER RISK",
            "risk_band": risk_band(p_default),
            "recommendation": recommendation,
            "adverse_action_codes": build_adverse_action_codes(contributions, recommendation["action"]),
            "credit_score": score,
            "score_min": 300,
            "score_max": 900,
            "probability_of_default": _shown(p_default),
            "good_credit_probability": _shown(p_good),
            "poor_credit_probability": _shown(p_default),
            "explanation": build_explanations(clean, contributions),
            "improvement_advice": build_advice(clean, contributions),
            "what_if": self._what_if(clean, p_good),
            "model": {"name": self.name, "version": self.version},
            "disclaimer": DISCLAIMER,
        }

    # ------------------------------------------------------------------
    def _what_if(self, d: dict, base_p_good: float) -> list[dict]:
        """Re-score the customer after one realistic change at a time."""
        income = d["monthly_income"]
        scenarios = []

        if d["credit_utilization"] > 0.30:
            scenarios.append(("Bring credit utilization down to 30%", {"credit_utilization": 0.30}))
        if d["existing_loans"] > 0:
            share = (d["existing_loans"] - 1) / d["existing_loans"]
            scenarios.append((
                "Close one existing loan",
                {"existing_loans": d["existing_loans"] - 1,
                 "existing_emi": d["existing_emi"] * share,
                 "dti_ratio": d["dti_ratio"] * share},
            ))
        if d["cibil_score"] <= 860:
            scenarios.append(("Raise your CIBIL score by 40 points", {"cibil_score": d["cibil_score"] + 40}))
        if d["savings_balance"] < 6 * income:
            scenarios.append(("Build savings to 6 months of income", {"savings_balance": 6 * income}))
        scenarios.append(("Ask for a 25% smaller loan", {"new_loan_amount": d["new_loan_amount"] * 0.75}))

        base_score = to_score(base_p_good)
        results = []
        for label, change in scenarios:
            new_p = self._p_good({**d, **change})
            gain = to_score(new_p) - base_score   # what the customer would actually see
            if gain >= 5:
                results.append({
                    "change": label,
                    "score_gain": int(gain),
                    "new_score": to_score(new_p),
                    "new_good_credit_probability": round(new_p * 100, 1),
                })
        results.sort(key=lambda r: r["score_gain"], reverse=True)
        return results[:3]
