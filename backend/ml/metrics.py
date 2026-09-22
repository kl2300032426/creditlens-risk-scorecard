"""Metrics used by the training, evaluation and fairness scripts."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    log_loss,
    make_scorer,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def ks_statistic(y_true, p_good) -> float:
    """Kolmogorov-Smirnov: max gap between good and bad score distributions."""
    fpr, tpr, _ = roc_curve(y_true, p_good)
    return float(np.max(tpr - fpr))


def expected_calibration_error(y_true, p, bins: int = 10) -> float:
    y_true = np.asarray(y_true)
    p = np.asarray(p)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    ece = 0.0
    for b in range(bins):
        mask = idx == b
        if mask.any():
            ece += mask.mean() * abs(y_true[mask].mean() - p[mask].mean())
    return float(ece)


def evaluate(y_true, p_good, threshold: float = 0.5) -> dict:
    """Full metric set for one set of predictions."""
    y_true = np.asarray(y_true)
    p_good = np.asarray(p_good)
    pred = (p_good >= threshold).astype(int)
    auc = roc_auc_score(y_true, p_good)
    tn = int(((pred == 0) & (y_true == 0)).sum())
    fp = int(((pred == 1) & (y_true == 0)).sum())
    fn = int(((pred == 0) & (y_true == 1)).sum())
    tp = int(((pred == 1) & (y_true == 1)).sum())
    return {
        "roc_auc": float(auc),
        "gini": float(2 * auc - 1),
        "ks": ks_statistic(y_true, p_good),
        "accuracy": float(accuracy_score(y_true, pred)),
        "precision_good": float(precision_score(y_true, pred, zero_division=0)),
        "recall_good": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "brier": float(brier_score_loss(y_true, p_good)),
        "log_loss": float(log_loss(y_true, np.clip(p_good, 1e-6, 1 - 1e-6))),
        "ece": expected_calibration_error(y_true, p_good),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "threshold": threshold,
    }


def threshold_table(y_true, p_good, thresholds=(0.3, 0.4, 0.5, 0.6, 0.7)) -> list[dict]:
    """What happens to approval rate and bad rate if the cut-off moves."""
    y_true = np.asarray(y_true)
    p_good = np.asarray(p_good)
    rows = []
    for t in thresholds:
        approved = p_good >= t
        n_app = int(approved.sum())
        bad_rate = float((y_true[approved] == 0).mean()) if n_app else float("nan")
        rows.append(
            {
                "threshold": t,
                "approval_rate": float(approved.mean()),
                "bad_rate_among_approved": bad_rate,
                "good_customers_approved": float(approved[y_true == 1].mean()),
            }
        )
    return rows


# Scorers for cross_validate (sklearn >= 1.4 syntax).
CV_SCORERS = {
    "roc_auc": "roc_auc",
    "neg_brier": "neg_brier_score",
    "neg_log_loss": "neg_log_loss",
    "accuracy": "accuracy",
    "ks": make_scorer(ks_statistic, response_method="predict_proba"),
}
