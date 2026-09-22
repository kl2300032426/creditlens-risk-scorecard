# Model card — CreditLens credit-risk scorecard

| | |
|---|---|
| Model | **Logistic Regression** (version `2026.09.21-f67b27`) |
| Trained | 2026-09-21T18:26:49+00:00 |
| Data | Synthetic Home-Credit-style data, 8,000 customers (6,400 train / 1,600 test) |
| Target | `credit_risk`: **1 = good credit**, 0 = poor credit |
| Decision rule | Approve when P(good credit) ≥ 0.5 |
| Not used as inputs | sex, age (audit only) |

## Why this model
Highest cross-validated AUC (0.9635) among the models whose predictions can be explained exactly. The ensemble scores about the same but cannot be explained exactly, so it is a benchmark only.

## Comparison

Cross-validation is 5-fold × 2 repeats on the **training** set. The test set was used once, at the end.

| Model | CV AUC | CV KS | CV Brier | Test AUC | Test accuracy |
|---|---|---|---|---|---|
| Logistic Regression **(champion)** | 0.9635 ± 0.0025 | 0.793 | 0.0768 | 0.9679 | 0.897 |
| Random Forest | 0.9448 ± 0.0039 | 0.741 | 0.0955 | 0.9541 | 0.877 |
| XGBoost | 0.9623 ± 0.0026 | 0.787 | 0.0778 | 0.9683 | 0.898 |
| LightGBM | 0.9610 ± 0.0029 | 0.783 | 0.0794 | 0.9665 | 0.896 |
| Ensemble (LR + LightGBM) | 0.9642 ± 0.0025 | 0.792 | 0.0760 | 0.9691 | 0.896 |

Original project baseline (XGBoost, untuned, with sex and age): test AUC 0.9649, accuracy 0.889.

Models within one standard error of each other are treated as tied. The simplest that can be explained exactly wins.

## Test performance (Logistic Regression)

ROC-AUC **0.9679** · Gini 0.936 · KS 0.800 · accuracy 0.897 ·
precision 0.902 · recall 0.892 · Brier 0.0720 · calibration error 0.018

Confusion matrix: TP 714 · FP 78 · TN 722 · FN 86

### Moving the cut-off

| Cut-off | Approval rate | Bad rate among approved |
|---|---|---|
| 0.3 | 56% | 16.2% |
| 0.4 | 53% | 13.3% |
| 0.5 | 50% | 9.8% |
| 0.6 | 46% | 7.0% |
| 0.7 | 42% | 4.6% |

## Fairness
| Attribute | Parity gap | Impact ratio | Equalised-odds gap | Result |
|---|---|---|---|---|
| sex | 0.047 | 0.910 | 0.031 | PASS |
| age_group | 0.056 | 0.894 | 0.060 | PASS |

Sex and age are not model inputs. A proxy test (can the other features predict sex or age?) is in `fairness_report.md`.

## Limits — please read
* The data is **synthetic** and almost linear, so simple models do as well as complex ones. Results on real lending data will differ.
* The 50 / 50 good-to-bad split is artificial. "Probability of default" here is not a real-world default rate.
* Customer self-assessment uses numbers the customer types in, including verification flags. It is an estimate, not a decision.
* Re-run `python -m ml.train` and `python -m ml.fairness` on real data before any production use.

Charts: `model_comparison.png`, `roc_curves.png`, `calibration.png`, `score_distribution.png`, `feature_importance.png`.
