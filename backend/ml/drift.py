"""Population Stability Index (PSI) drift monitoring for CreditLens scores."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ml.scorecard import to_score

PSI_STABLE_LIMIT = 0.10
PSI_ALERT_LIMIT = 0.25
MIN_LIVE_SAMPLES = 20
_EPS = 1e-6


def calculate_psi(expected: list[float] | np.ndarray, actual: list[float] | np.ndarray, bins: int = 10) -> float:
    """Compute PSI between baseline (expected) and live (actual) score arrays."""
    exp = np.asarray(expected, dtype=float)
    act = np.asarray(actual, dtype=float)
    if len(exp) == 0 or len(act) == 0:
        return 0.0
    quantiles = np.linspace(0, 100, bins + 1)
    edges = np.unique(np.percentile(exp, quantiles))
    if len(edges) < 3:
        edges = np.linspace(300.0, 900.0, bins + 1)
    else:
        edges[0] = -np.inf
        edges[-1] = np.inf
    exp_counts, _ = np.histogram(exp, bins=edges)
    act_counts, _ = np.histogram(act, bins=edges)
    exp_pct = np.clip(exp_counts / exp_counts.sum(), _EPS, None)
    act_pct = np.clip(act_counts / act_counts.sum(), _EPS, None)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def psi_status(psi_value: float) -> str:
    if psi_value < PSI_STABLE_LIMIT:
        return "stable"
    if psi_value < PSI_ALERT_LIMIT:
        return "moderate_shift"
    return "significant_shift"


def load_baseline_scores(predictions_csv: Path) -> list[int]:
    """Read reference hold-out probabilities and convert to 300-900 scorecard scores."""
    path = Path(predictions_csv)
    if not path.exists():
        return []
    df = pd.read_csv(path)
    for col in ("p_good", "good_credit_probability", "prob_good", "probability"):
        if col in df.columns:
            return [to_score(float(v)) for v in df[col].dropna()]
    if "score" in df.columns:
        return [int(round(float(v))) for v in df["score"].dropna()]
    return []


def evaluate_score_drift(baseline_scores: list[float], live_scores: list[float]) -> dict:
    """Summarize PSI drift status comparing live assessments to baseline."""
    if not baseline_scores:
        return {
            "status": "baseline_missing",
            "psi": None,
            "baseline_n": 0,
            "live_n": len(live_scores),
            "message": "Baseline predictions CSV not found. Run python -m ml.train to generate it.",
        }
    if len(live_scores) < MIN_LIVE_SAMPLES:
        return {
            "status": "insufficient_data",
            "psi": None,
            "baseline_n": len(baseline_scores),
            "live_n": len(live_scores),
            "min_live_required": MIN_LIVE_SAMPLES,
            "message": f"At least {MIN_LIVE_SAMPLES} live assessments are required to compute PSI.",
        }
    psi = round(calculate_psi(baseline_scores, live_scores), 4)
    return {
        "status": psi_status(psi),
        "psi": psi,
        "baseline_n": len(baseline_scores),
        "live_n": len(live_scores),
        "baseline_mean_score": round(float(np.mean(baseline_scores)), 1),
        "live_mean_score": round(float(np.mean(live_scores)), 1),
        "thresholds": {"stable_below": PSI_STABLE_LIMIT, "alert_at_or_above": PSI_ALERT_LIMIT},
    }
