"""
Train, compare and select the CreditLens credit-risk model.

Run from the backend folder:

    python -m ml.train

What this script does (and what the old train.py / final_model.py did not):

1. Splits the data ONCE. The 20 % test set is only used at the very end.
2. Tunes five candidate models with cross-validation on the training set only.
3. Compares them with a second, different repeated cross-validation, so the
   comparison is not inflated by the tuning.
4. Picks the champion with the "one standard error" rule: if several models
   are statistically tied, the simpler / more explainable one wins.
5. Evaluates the champion on the untouched test set a single time.
6. Saves ONE artifact (model + metadata + SHAP background) plus reports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import warnings
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from lightgbm import LGBMClassifier
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    RandomizedSearchCV,
    RepeatedStratifiedKFold,
    StratifiedKFold,
    cross_validate,
)
from xgboost import XGBClassifier

from ml.data import SEED, TEST_SIZE, get_split, load_dataset
from ml.features import (
    MODEL_INPUT_COLUMNS,
    MODEL_NUMERIC,
    MONOTONE_DIRECTION,
    make_pipeline,
    transformed_feature_names,
)
from ml.metrics import CV_SCORERS, evaluate, threshold_table
from ml.scorecard import DEFAULT_THRESHOLD, scorecard_info
from paths import MODEL_PATH, REPORTS_DIR

warnings.filterwarnings("ignore")

# Lower rank = simpler and easier to explain to a customer or a regulator.
INTERPRETABILITY_RANK = {
    "Logistic Regression": 1,
    "Random Forest": 3,
    "XGBoost": 2,
    "LightGBM": 2,
    "Ensemble (LR + LightGBM)": 4,
}
EXPLAINABLE_EXACTLY = {"Logistic Regression", "Random Forest", "XGBoost", "LightGBM"}


def monotone_constraints() -> list[int]:
    """Constraint vector in the exact column order the preprocessor emits."""
    return [MONOTONE_DIRECTION.get(name, 0) for name in transformed_feature_names()]


def build_candidates(n_iter: int):
    """Return {name: (pipeline, param_space, search_kind)}."""
    mono = monotone_constraints()

    lr = make_pipeline(LogisticRegression(max_iter=5000), scale=True)
    lr_space = {"model__C": [0.03, 0.1, 0.3, 1.0, 3.0]}

    rf = make_pipeline(
        RandomForestClassifier(n_estimators=200, random_state=SEED, n_jobs=1), scale=False
    )
    rf_space = {
        "model__max_depth": [4, 6, 8, 12],
        "model__min_samples_leaf": [5, 10, 20, 40],
        "model__max_features": ["sqrt", 0.5],
    }

    xgb = make_pipeline(
        XGBClassifier(
            eval_metric="logloss",
            random_state=SEED,
            n_jobs=1,
            monotone_constraints=tuple(mono),
            tree_method="hist",
        ),
        scale=False,
    )
    xgb_space = {
        "model__n_estimators": [200, 400, 600],
        "model__max_depth": [2, 3, 4],
        "model__learning_rate": [0.02, 0.04, 0.08],
        "model__subsample": [0.7, 0.85, 1.0],
        "model__colsample_bytree": [0.6, 0.8, 1.0],
        "model__min_child_weight": [1, 5, 10],
        "model__reg_lambda": [1, 5, 10],
    }

    lgbm = make_pipeline(
        LGBMClassifier(
            random_state=SEED,
            n_jobs=1,
            verbose=-1,
            subsample_freq=1,
            monotone_constraints=mono,
        ),
        scale=False,
    )
    lgbm_space = {
        "model__n_estimators": [200, 400, 600],
        "model__num_leaves": [4, 8, 16],
        "model__learning_rate": [0.02, 0.04, 0.08],
        "model__min_child_samples": [20, 40, 80],
        "model__subsample": [0.7, 0.85, 1.0],
        "model__colsample_bytree": [0.6, 0.8, 1.0],
        "model__reg_lambda": [1, 5, 10],
    }

    return {
        "Logistic Regression": (lr, lr_space, "grid"),
        "Random Forest": (rf, rf_space, n_iter),
        "XGBoost": (xgb, xgb_space, n_iter),
        "LightGBM": (lgbm, lgbm_space, n_iter),
    }


def tune(name, pipeline, space, kind, X, y, cv):
    start = time.time()
    if kind == "grid":
        search = GridSearchCV(pipeline, space, cv=cv, scoring="roc_auc", n_jobs=1)
    else:
        search = RandomizedSearchCV(
            pipeline, space, n_iter=kind, cv=cv, scoring="roc_auc",
            random_state=SEED, n_jobs=1,
        )
    search.fit(X, y)
    print(f"  {name:<22} tuned in {time.time() - start:5.0f}s  "
          f"CV AUC {search.best_score_:.4f}  {clean_params(search.best_params_)}")
    return search.best_estimator_, search.best_params_


def clean_params(params: dict) -> dict:
    return {k.replace("model__", ""): (float(v) if isinstance(v, np.floating) else v)
            for k, v in params.items()}


def build_ensemble(lr_pipe, lgbm_pipe):
    """Soft-vote LR and LightGBM. Kept as a benchmark, not eligible as champion."""
    return make_pipeline(
        VotingClassifier(
            [("lr", clone(lr_pipe.named_steps["model"])),
             ("lgbm", clone(lgbm_pipe.named_steps["model"]))],
            voting="soft",
        ),
        scale=True,
    )


def compare(models: dict, X, y):
    """Repeated CV (different seed than tuning) on the training set."""
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=2, random_state=7)
    rows = {}
    for name, pipe in models.items():
        res = cross_validate(pipe, X, y, cv=cv, scoring=CV_SCORERS, n_jobs=1)
        auc = res["test_roc_auc"]
        rows[name] = {
            "cv_roc_auc_mean": float(auc.mean()),
            "cv_roc_auc_std": float(auc.std(ddof=1)),
            "cv_roc_auc_se": float(auc.std(ddof=1) / np.sqrt(len(auc))),
            "cv_ks": float(res["test_ks"].mean()),
            "cv_brier": float(-res["test_neg_brier"].mean()),
            "cv_log_loss": float(-res["test_neg_log_loss"].mean()),
            "cv_accuracy": float(res["test_accuracy"].mean()),
        }
        print(f"  {name:<26} AUC {rows[name]['cv_roc_auc_mean']:.4f} "
              f"± {rows[name]['cv_roc_auc_std']:.4f}   KS {rows[name]['cv_ks']:.3f}   "
              f"Brier {rows[name]['cv_brier']:.4f}")
    return rows


def pick_champion(table: dict) -> tuple[str, str]:
    """One-standard-error rule among models that can be explained exactly."""
    eligible = {n: r for n, r in table.items() if n in EXPLAINABLE_EXACTLY}
    best = max(eligible, key=lambda n: eligible[n]["cv_roc_auc_mean"])
    threshold = eligible[best]["cv_roc_auc_mean"] - eligible[best]["cv_roc_auc_se"]
    tied = [n for n, r in eligible.items() if r["cv_roc_auc_mean"] >= threshold]
    champion = min(tied, key=lambda n: (INTERPRETABILITY_RANK[n], -eligible[n]["cv_roc_auc_mean"]))
    if champion == best:
        reason = (
            f"Highest cross-validated AUC ({eligible[best]['cv_roc_auc_mean']:.4f}) among the models "
            f"whose predictions can be explained exactly. The ensemble scores about the same "
            f"but cannot be explained exactly, so it is a benchmark only."
        )
    else:
        reason = (
            f"Statistically tied with the top model ({best}, "
            f"AUC {eligible[best]['cv_roc_auc_mean']:.4f}) within one standard error, "
            f"so the simpler and more explainable model was chosen."
        )
    return champion, reason


def main(n_iter: int, make_plots: bool):
    t0 = time.time()
    REPORTS_DIR.mkdir(exist_ok=True)
    MODEL_PATH.parent.mkdir(exist_ok=True)

    print("=" * 70)
    print("1. LOAD AND SPLIT")
    print("=" * 70)
    df = load_dataset()
    X_train, X_test, y_train, y_test, prot_train, prot_test = get_split(df)
    y_all = pd.concat([y_train, y_test])
    print(f"rows: {len(df)}  train: {len(X_train)}  test: {len(X_test)}  "
          f"good-credit share: {y_all.mean():.1%}")
    print(f"missing values: {int(pd.concat([X_train, X_test]).isna().sum().sum())} "
          f"(handled by median / most-frequent imputation inside the pipeline)")

    print("\n" + "=" * 70)
    print("2. TUNE CANDIDATES (training data only)")
    print("=" * 70)
    tune_cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
    tuned, best_params = {}, {}
    for name, (pipe, space, kind) in build_candidates(n_iter).items():
        tuned[name], best_params[name] = tune(name, pipe, space, kind, X_train, y_train, tune_cv)
    tuned["Ensemble (LR + LightGBM)"] = build_ensemble(tuned["Logistic Regression"], tuned["LightGBM"])

    print("\n" + "=" * 70)
    print("3. COMPARE (repeated 5x2 CV on training data, new seed)")
    print("=" * 70)
    table = compare(tuned, X_train, y_train)

    champion_name, reason = pick_champion(table)
    print(f"\nCHAMPION: {champion_name}\n  {reason}")

    print("\n" + "=" * 70)
    print("4. FINAL TEST (used once)")
    print("=" * 70)
    test_results, test_probs = {}, {}
    for name, pipe in tuned.items():
        fitted = clone(pipe).fit(X_train, y_train)
        tuned[name] = fitted
        p = fitted.predict_proba(X_test)[:, 1]
        test_probs[name] = p
        test_results[name] = evaluate(y_test, p, DEFAULT_THRESHOLD)
        r = test_results[name]
        flag = "  <== champion" if name == champion_name else ""
        print(f"  {name:<26} AUC {r['roc_auc']:.4f}  KS {r['ks']:.3f}  "
              f"Acc {r['accuracy']:.3f}  Brier {r['brier']:.4f}{flag}")

    champion = tuned[champion_name]
    champ_test = test_results[champion_name]
    print(f"\nConfusion matrix (champion): {champ_test['confusion_matrix']}")
    print("Threshold analysis:")
    thresholds = threshold_table(y_test, test_probs[champion_name])
    for row in thresholds:
        print(f"  cut-off {row['threshold']:.1f}: approves {row['approval_rate']:.0%}, "
              f"bad rate among approved {row['bad_rate_among_approved']:.1%}")

    # ---- baseline (the original project's XGBoost) for an honest before/after
    print("\n" + "=" * 70)
    print("5. BASELINE FROM THE ORIGINAL PROJECT (for reference)")
    print("=" * 70)
    baseline = legacy_baseline(X_train, y_train, X_test, y_test, df.loc[X_train.index], df.loc[X_test.index])
    print(f"  original XGBoost (with sex + age, no tuning): AUC {baseline['roc_auc']:.4f}  "
          f"Acc {baseline['accuracy']:.3f}")

    # ---- persist
    background = X_train.sample(n=min(100, len(X_train)), random_state=SEED)
    data_hash = hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()[:12]
    version = datetime.now(timezone.utc).strftime("%Y.%m.%d") + f"-{data_hash[:6]}"
    metadata = {
        "model_name": champion_name,
        "model_version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "selection_reason": reason,
        "threshold": DEFAULT_THRESHOLD,
        "target_convention": "1 = good credit, 0 = poor credit",
        "input_columns": MODEL_INPUT_COLUMNS,
        "model_numeric_features": MODEL_NUMERIC,
        "excluded_protected_attributes": ["sex", "age"],
        "best_params": {champion_name: clean_params(best_params.get(champion_name, {}))},
        "sklearn_version": sklearn.__version__,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "data_fingerprint": data_hash,
        "scorecard": scorecard_info(),
        "test_metrics": champ_test,
    }
    joblib.dump({"pipeline": champion, "background": background, "metadata": metadata}, MODEL_PATH, compress=3)
    print(f"\nSaved model -> {MODEL_PATH}")

    report = {
        "metadata": metadata,
        "cv_comparison": table,
        "test_results": test_results,
        "threshold_analysis": thresholds,
        "original_baseline": baseline,
        "tuned_parameters": {k: clean_params(v) for k, v in best_params.items()},
    }
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(report, indent=2))
    (REPORTS_DIR / "test_predictions.csv").write_text(
        pd.DataFrame({"y_true": y_test.values, "p_good": test_probs[champion_name]}).to_csv(index=False)
    )

    if make_plots:
        from ml.plots import make_all_plots
        make_all_plots(champion_name, champion, table, test_probs, y_test, X_test)
    print(f"Reports -> {REPORTS_DIR}   (total {time.time() - t0:.0f}s)")


def legacy_baseline(X_train, y_train, X_test, y_test, df_train, df_test) -> dict:
    """Re-create the original XGBoost (sex and age included, default-ish params)."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    cats = ["sex", "employment_type", "loan_purpose"]
    nums = ["age"] + [c for c in MODEL_INPUT_COLUMNS if c not in ("employment_type", "loan_purpose")]
    pre = ColumnTransformer([
        ("num", Pipeline([("i", SimpleImputer(strategy="median")), ("s", StandardScaler())]), nums),
        ("cat", Pipeline([("i", SimpleImputer(strategy="most_frequent")),
                          ("e", OneHotEncoder(handle_unknown="ignore"))]), cats),
    ])
    model = Pipeline([("p", pre), ("m", XGBClassifier(
        n_estimators=200, max_depth=4, learning_rate=0.05, subsample=0.9,
        colsample_bytree=0.9, eval_metric="logloss", random_state=SEED, n_jobs=1))])
    cols = nums + cats
    model.fit(df_train[cols], y_train)
    p = model.predict_proba(df_test[cols])[:, 1]
    return evaluate(y_test, p, 0.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train the CreditLens model")
    parser.add_argument("--n-iter", type=int, default=10, help="random-search draws per tree model")
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()
    main(args.n_iter, make_plots=not args.no_plots)
