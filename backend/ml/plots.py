"""Charts saved to backend/reports/ after training."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import roc_curve

from ml.explain import Explainer
from ml.features import group_of  # noqa: F401  (kept for readers of this module)
from ml.scorecard import to_score
from paths import REPORTS_DIR

NAVY, BLUE, GREEN, RED, GREY = "#0f2557", "#2563eb", "#16a34a", "#dc2626", "#94a3b8"
LABELS = {
    "cibil_score": "CIBIL score", "income": "Monthly income",
    "employment_years": "Employment years", "employment_type": "Employment type",
    "past_loans": "Past loans", "on_time_payments": "On-time payments",
    "late_payments": "Late payments", "defaults": "Defaults",
    "existing_loans": "Existing loans", "existing_emi": "Existing EMI",
    "credit_utilization": "Credit utilisation", "dti_ratio": "Debt-to-income",
    "bank_balance": "Bank balance", "savings_balance": "Savings",
    "loan_size": "Loan size", "loan_affordability": "Loan affordability",
    "loan_purpose": "Loan purpose", "verification": "Verification checks",
    "collateral": "Collateral",
}


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=NAVY)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25)


def make_all_plots(champion_name, champion, cv_table, test_probs, y_test, X_test):
    REPORTS_DIR.mkdir(exist_ok=True)
    y = np.asarray(y_test)

    # 1. Model comparison (CV AUC with error bars)
    names = list(cv_table)
    means = [cv_table[n]["cv_roc_auc_mean"] for n in names]
    errs = [cv_table[n]["cv_roc_auc_std"] for n in names]
    fig, ax = plt.subplots(figsize=(8, 4))
    colors = [BLUE if n == champion_name else GREY for n in names]
    ax.barh(names, means, xerr=errs, color=colors, capsize=4)
    ax.set_xlim(min(means) - 0.02, max(means) + 0.01)
    for i, m in enumerate(means):
        ax.text(m + 0.0005, i, f"{m:.4f}", va="center", fontsize=9)
    _style(ax, "Cross-validated ROC-AUC (training data, 5x2 CV)")
    ax.invert_yaxis()
    fig.tight_layout(); fig.savefig(REPORTS_DIR / "model_comparison.png", dpi=150); plt.close(fig)

    # 2. ROC curves
    fig, ax = plt.subplots(figsize=(5.5, 5))
    for n, p in test_probs.items():
        fpr, tpr, _ = roc_curve(y, p)
        ax.plot(fpr, tpr, lw=2.2 if n == champion_name else 1.2,
                color=BLUE if n == champion_name else None, label=n)
    ax.plot([0, 1], [0, 1], "--", color=GREY)
    ax.set_xlabel("False positive rate"); ax.set_ylabel("True positive rate")
    ax.legend(fontsize=8, loc="lower right"); _style(ax, "ROC curves (test set)")
    fig.tight_layout(); fig.savefig(REPORTS_DIR / "roc_curves.png", dpi=150); plt.close(fig)

    # 3. Calibration
    p = test_probs[champion_name]
    frac, mean_pred = calibration_curve(y, p, n_bins=10, strategy="quantile")
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.plot([0, 1], [0, 1], "--", color=GREY, label="Perfect")
    ax.plot(mean_pred, frac, "o-", color=BLUE, label=champion_name)
    ax.set_xlabel("Predicted probability of good credit"); ax.set_ylabel("Actual share good")
    ax.legend(); _style(ax, "Calibration (test set)")
    fig.tight_layout(); fig.savefig(REPORTS_DIR / "calibration.png", dpi=150); plt.close(fig)

    # 4. Score distribution
    scores = np.array([to_score(v) for v in p])
    fig, ax = plt.subplots(figsize=(8, 4))
    bins = np.linspace(300, 900, 41)
    ax.hist(scores[y == 0], bins=bins, alpha=0.75, color=RED, label="Poor credit")
    ax.hist(scores[y == 1], bins=bins, alpha=0.75, color=GREEN, label="Good credit")
    ax.axvline(600, color=NAVY, ls="--", lw=1)
    ax.set_xlabel("CreditLens score"); ax.set_ylabel("Customers")
    ax.legend(); _style(ax, "Score separation (test set)")
    fig.tight_layout(); fig.savefig(REPORTS_DIR / "score_distribution.png", dpi=150); plt.close(fig)

    # 5. Global importance (mean |SHAP|, grouped)
    try:
        explainer = Explainer(champion, X_test.sample(min(100, len(X_test)), random_state=1))
        imp = explainer.global_importance(X_test).head(12)[::-1]
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.barh([LABELS.get(i, i) for i in imp.index], imp.values, color=BLUE)
        ax.set_xlabel("Mean |SHAP| (log-odds)")
        _style(ax, "What drives the score (top 12 factors)")
        fig.tight_layout(); fig.savefig(REPORTS_DIR / "feature_importance.png", dpi=150); plt.close(fig)
    except Exception as exc:  # plots must never break training
        print("  (skipped importance plot:", exc, ")")
