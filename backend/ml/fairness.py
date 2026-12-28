"""
Fairness audit for the saved CreditLens model.

Run from the backend folder:   python -m ml.fairness

Sex and age are NOT inputs to the model. This script checks that the model
still treats groups similarly, and that the other features do not act as a
hidden proxy for them.

Checks
------
* Selection (approval) rate per group and the demographic-parity gap.
* Disparate-impact ratio. The "four-fifths rule" flags ratios below 0.80.
* Equalised odds: gaps in true-positive and false-positive rate.
* Bootstrap 95 % interval for the parity gap (small groups are noisy).
* Proxy test: can sex or age be predicted from the model features?
"""

from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_predict

from ml.data import get_split
from ml.features import make_pipeline
from ml.scorecard import DEFAULT_THRESHOLD, to_score
from paths import MODEL_PATH, REPORTS_DIR

AGE_BINS = [17, 30, 40, 50, 120]
AGE_LABELS = ["18-30", "31-40", "41-50", "51+"]
FOUR_FIFTHS = 0.80
PARITY_GAP_LIMIT = 0.10
ODDS_GAP_LIMIT = 0.10


def group_table(y_true, p_good, groups, threshold) -> pd.DataFrame:
    pred = (p_good >= threshold).astype(int)
    rows = []
    for g in sorted(groups.dropna().unique(), key=str):
        m = (groups == g).to_numpy()
        yt, yp, pp = y_true[m], pred[m], p_good[m]
        rows.append({
            "group": str(g),
            "n": int(m.sum()),
            "approval_rate": float(yp.mean()),
            "tpr_good_approved": float(yp[yt == 1].mean()) if (yt == 1).any() else np.nan,
            "fpr_bad_approved": float(yp[yt == 0].mean()) if (yt == 0).any() else np.nan,
            "accuracy": float((yp == yt).mean()),
            "auc": float(roc_auc_score(yt, pp)) if len(np.unique(yt)) > 1 else np.nan,
            "mean_score": float(np.mean([to_score(v) for v in pp])),
        })
    return pd.DataFrame(rows)


def summarise(table: pd.DataFrame) -> dict:
    sel = table["approval_rate"]
    dp_gap = float(sel.max() - sel.min())
    di_ratio = float(sel.min() / sel.max()) if sel.max() > 0 else float("nan")
    tpr_gap = float(table["tpr_good_approved"].max() - table["tpr_good_approved"].min())
    fpr_gap = float(table["fpr_bad_approved"].max() - table["fpr_bad_approved"].min())
    return {
        "demographic_parity_gap": dp_gap,
        "disparate_impact_ratio": di_ratio,
        "tpr_gap": tpr_gap,
        "fpr_gap": fpr_gap,
        "equalized_odds_gap": max(tpr_gap, fpr_gap),
        "passes_four_fifths": bool(di_ratio >= FOUR_FIFTHS),
        "passes_parity_gap": bool(dp_gap <= PARITY_GAP_LIMIT),
        "passes_equalized_odds": bool(max(tpr_gap, fpr_gap) <= ODDS_GAP_LIMIT),
    }


def bootstrap_parity_gap(p_good, groups, threshold, n=500, seed=0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    approved = (p_good >= threshold).astype(int)
    g = groups.to_numpy()
    idx = np.arange(len(g))
    gaps = []
    for _ in range(n):
        s = rng.choice(idx, size=len(idx), replace=True)
        rates = pd.Series(approved[s]).groupby(g[s]).mean()
        gaps.append(rates.max() - rates.min())
    return float(np.percentile(gaps, 2.5)), float(np.percentile(gaps, 97.5))


def proxy_test(X: pd.DataFrame, target: pd.Series, label: str) -> dict:
    """Try to predict a protected attribute from the model inputs."""
    pipe = make_pipeline(
        HistGradientBoostingClassifier(max_depth=3, max_iter=150, random_state=0), scale=False
    )
    pred = cross_val_predict(pipe, X, target, cv=5, method="predict_proba")[:, 1]
    auc = float(roc_auc_score(target, pred))
    return {
        "attribute": label,
        "auc_predicting_attribute": auc,
        "verdict": "no meaningful proxy" if auc < 0.60 else "POSSIBLE PROXY - investigate",
    }


def verdict_for_summary(summary: dict, parity_limit: float = PARITY_GAP_LIMIT) -> str:
    """PASS only when all point-estimate gates AND the parity-gap 95% CI upper bound pass."""
    gates_ok = all(summary[k] for k in ("passes_four_fifths", "passes_parity_gap", "passes_equalized_odds"))
    ci = summary.get("parity_gap_95ci")
    ci_ok = True if not ci else float(ci[1]) <= parity_limit
    summary["passes_parity_gap_ci"] = ci_ok
    return "PASS" if (gates_ok and ci_ok) else "REVIEW"


def main():
    artifact = joblib.load(MODEL_PATH)
    pipeline = artifact["pipeline"]
    threshold = artifact["metadata"].get("threshold", DEFAULT_THRESHOLD)

    X_train, X_test, y_train, y_test, prot_train, prot_test = get_split()
    y = y_test.to_numpy()
    p = pipeline.predict_proba(X_test)[:, 1]

    sex = prot_test["sex"].reset_index(drop=True)
    age_group = pd.cut(prot_test["age"], AGE_BINS, labels=AGE_LABELS).astype(str).reset_index(drop=True)

    report = {"model": artifact["metadata"]["model_name"], "threshold": threshold, "attributes": {}}
    lines = [f"# Fairness audit — {report['model']}", "",
             f"Approval cut-off: P(good) ≥ {threshold}. Test set: {len(y)} customers.",
             "Sex and age are **not** model inputs; they are used here only for auditing.", ""]

    for label, groups in [("sex", sex), ("age_group", age_group)]:
        table = group_table(y, p, groups, threshold)
        summary = summarise(table)
        lo, hi = bootstrap_parity_gap(p, groups, threshold)
        summary["parity_gap_95ci"] = [lo, hi]
        report["attributes"][label] = {"groups": table.round(4).to_dict("records"), "summary": summary}

        print(f"\n=== {label.upper()} ===")
        print(table.round(3).to_string(index=False))
        print(f"parity gap {summary['demographic_parity_gap']:.3f} "
              f"(95% CI {lo:.3f}-{hi:.3f}) | impact ratio {summary['disparate_impact_ratio']:.3f} | "
              f"equalised-odds gap {summary['equalized_odds_gap']:.3f}")
        verdict = verdict_for_summary(summary)
        print("result:", verdict)
        summary["verdict"] = verdict

        ci_note = "" if summary.get("passes_parity_gap_ci", True) else " — CI upper bound exceeds limit"
        lines += [f"## {label}", "", table.round(3).to_markdown(index=False), "",
                  f"* Demographic-parity gap: **{summary['demographic_parity_gap']:.3f}** "
                  f"(95 % CI {lo:.3f}–{hi:.3f}, limit {PARITY_GAP_LIMIT}{ci_note})",
                  f"* Disparate-impact ratio: **{summary['disparate_impact_ratio']:.3f}** (four-fifths rule ≥ {FOUR_FIFTHS})",
                  f"* Equalised-odds gap: **{summary['equalized_odds_gap']:.3f}** (limit {ODDS_GAP_LIMIT})",
                  f"* Result: **{verdict}**", ""]

    proxies = [
        proxy_test(X_train, (prot_train["sex"] == "female").astype(int), "sex"),
        proxy_test(X_train, (prot_train["age"] >= 45).astype(int), "age (45+)"),
    ]
    report["proxy_tests"] = proxies
    print("\n=== PROXY TEST (can the features predict the protected attribute?) ===")
    lines += ["## Proxy test", "", "AUC of a model that tries to predict the attribute from the "
              "scoring features. 0.50 means no information; above 0.60 deserves investigation.", ""]
    for r in proxies:
        print(f"{r['attribute']:<10} AUC {r['auc_predicting_attribute']:.3f}  -> {r['verdict']}")
        lines.append(f"* {r['attribute']}: AUC **{r['auc_predicting_attribute']:.3f}** — {r['verdict']}")

    lines += ["", "> The data set is synthetic, so a clean result here does not prove a real "
              "portfolio would be fair. Repeat this audit on real data before any production use."]
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "fairness_report.json").write_text(json.dumps(report, indent=2))
    (REPORTS_DIR / "fairness_report.md").write_text("\n".join(lines))
    print(f"\nSaved -> {REPORTS_DIR / 'fairness_report.md'}")


if __name__ == "__main__":
    main()
