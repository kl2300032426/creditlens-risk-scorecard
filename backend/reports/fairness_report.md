# Fairness audit — Logistic Regression

Approval cut-off: P(good) ≥ 0.5. Test set: 1600 customers.
Sex and age are **not** model inputs; they are used here only for auditing.

## sex

| group   |   n |   approval_rate |   tpr_good_approved |   fpr_bad_approved |   accuracy |   auc |   mean_score |
|:--------|----:|----------------:|--------------------:|-------------------:|-----------:|------:|-------------:|
| female  | 676 |           0.522 |               0.876 |              0.115 |       0.88 | 0.96  |      610.698 |
| male    | 924 |           0.475 |               0.906 |              0.086 |       0.91 | 0.974 |      589.744 |

* Demographic-parity gap: **0.047** (95 % CI 0.006–0.092, limit 0.1)
* Disparate-impact ratio: **0.910** (four-fifths rule ≥ 0.8)
* Equalised-odds gap: **0.031** (limit 0.1)
* Result: **PASS**

## age_group

| group   |   n |   approval_rate |   tpr_good_approved |   fpr_bad_approved |   accuracy |   auc |   mean_score |
|:--------|----:|----------------:|--------------------:|-------------------:|-----------:|------:|-------------:|
| 18-30   | 344 |           0.471 |               0.868 |              0.065 |      0.901 | 0.964 |      597.997 |
| 31-40   | 376 |           0.527 |               0.916 |              0.124 |      0.896 | 0.97  |      612.923 |
| 41-50   | 347 |           0.476 |               0.86  |              0.097 |      0.882 | 0.961 |      582.827 |
| 51+     | 533 |           0.501 |               0.913 |              0.1   |      0.906 | 0.974 |      599.144 |

* Demographic-parity gap: **0.056** (95 % CI 0.023–0.131, limit 0.1)
* Disparate-impact ratio: **0.894** (four-fifths rule ≥ 0.8)
* Equalised-odds gap: **0.060** (limit 0.1)
* Result: **PASS**

## Proxy test

AUC of a model that tries to predict the attribute from the scoring features. 0.50 means no information; above 0.60 deserves investigation.

* sex: AUC **0.505** — no meaningful proxy
* age (45+): AUC **0.499** — no meaningful proxy

> The data set is synthetic, so a clean result here does not prove a real portfolio would be fair. Repeat this audit on real data before any production use.