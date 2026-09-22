"""Build reports/MODEL_CARD.md from the saved metrics.   python -m ml.model_card"""

from __future__ import annotations

import json

from paths import REPORTS_DIR


def main():
    m = json.loads((REPORTS_DIR / "metrics.json").read_text())
    meta, cv, test = m["metadata"], m["cv_comparison"], m["test_results"]
    champ = meta["model_name"]
    base = m["original_baseline"]
    t = meta["test_metrics"]
    cm = t["confusion_matrix"]

    rows = "\n".join(
        f"| {n}{' **(champion)**' if n == champ else ''} | {cv[n]['cv_roc_auc_mean']:.4f} ± {cv[n]['cv_roc_auc_std']:.4f} "
        f"| {cv[n]['cv_ks']:.3f} | {cv[n]['cv_brier']:.4f} | {test[n]['roc_auc']:.4f} | {test[n]['accuracy']:.3f} |"
        for n in cv
    )
    thr = "\n".join(
        f"| {r['threshold']:.1f} | {r['approval_rate']:.0%} | {r['bad_rate_among_approved']:.1%} |"
        for r in m["threshold_analysis"]
    )
    fair = ""
    fp = REPORTS_DIR / "fairness_report.json"
    if fp.exists():
        f = json.loads(fp.read_text())
        for attr, block in f["attributes"].items():
            s = block["summary"]
            fair += (f"| {attr} | {s['demographic_parity_gap']:.3f} | {s['disparate_impact_ratio']:.3f} "
                     f"| {s['equalized_odds_gap']:.3f} | {s['verdict']} |\n")
        fair = ("| Attribute | Parity gap | Impact ratio | Equalised-odds gap | Result |\n"
                "|---|---|---|---|---|\n" + fair)

    card = f"""# Model card — CreditLens credit-risk scorecard

| | |
|---|---|
| Model | **{champ}** (version `{meta['model_version']}`) |
| Trained | {meta['trained_at']} |
| Data | Synthetic Home-Credit-style data, {meta['train_rows'] + meta['test_rows']:,} customers ({meta['train_rows']:,} train / {meta['test_rows']:,} test) |
| Target | `credit_risk`: **1 = good credit**, 0 = poor credit |
| Decision rule | Approve when P(good credit) ≥ {meta['threshold']} |
| Not used as inputs | {', '.join(meta['excluded_protected_attributes'])} (audit only) |

## Why this model
{meta['selection_reason']}

## Comparison

Cross-validation is 5-fold × 2 repeats on the **training** set. The test set was used once, at the end.

| Model | CV AUC | CV KS | CV Brier | Test AUC | Test accuracy |
|---|---|---|---|---|---|
{rows}

Original project baseline (XGBoost, untuned, with sex and age): test AUC {base['roc_auc']:.4f}, accuracy {base['accuracy']:.3f}.

Models within one standard error of each other are treated as tied. The simplest that can be explained exactly wins.

## Test performance ({champ})

ROC-AUC **{t['roc_auc']:.4f}** · Gini {t['gini']:.3f} · KS {t['ks']:.3f} · accuracy {t['accuracy']:.3f} ·
precision {t['precision_good']:.3f} · recall {t['recall_good']:.3f} · Brier {t['brier']:.4f} · calibration error {t['ece']:.3f}

Confusion matrix: TP {cm['tp']} · FP {cm['fp']} · TN {cm['tn']} · FN {cm['fn']}

### Moving the cut-off

| Cut-off | Approval rate | Bad rate among approved |
|---|---|---|
{thr}

## Fairness
{fair}
Sex and age are not model inputs. A proxy test (can the other features predict sex or age?) is in `fairness_report.md`.

## Limits — please read
* The data is **synthetic** and almost linear, so simple models do as well as complex ones. Results on real lending data will differ.
* The 50 / 50 good-to-bad split is artificial. "Probability of default" here is not a real-world default rate.
* Customer self-assessment uses numbers the customer types in, including verification flags. It is an estimate, not a decision.
* Re-run `python -m ml.train` and `python -m ml.fairness` on real data before any production use.

Charts: `model_comparison.png`, `roc_curves.png`, `calibration.png`, `score_distribution.png`, `feature_importance.png`.
"""
    (REPORTS_DIR / "MODEL_CARD.md").write_text(card)
    print("Wrote", REPORTS_DIR / "MODEL_CARD.md")


if __name__ == "__main__":
    main()
