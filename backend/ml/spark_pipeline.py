"""
Apache Spark pipeline: data quality, feature preparation and a model cross-check.

    python -m ml.spark_pipeline

Why Spark here?  The project brief asks for Python + SQL/PostgreSQL + Apache Spark.
Spark does the work that has to scale to millions of loan records:

1. Data-quality checks (nulls, duplicates, impossible values).
2. The same feature engineering as the API, written in Spark, and checked for
   exact agreement with the pandas version used in production.
3. Group statistics by sex, age band, employment type and loan purpose.
4. A Spark MLlib logistic regression on the SAME train / test split, as an
   independent cross-check of the scikit-learn champion.
5. Cleaned features written as Parquet.

Results go to backend/reports/spark_report.json (shown on the Model & Fairness page).
Needs Java 11+ and:  pip install pyspark
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from pyspark.ml import Pipeline
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import Imputer, OneHotEncoder, StandardScaler, StringIndexer, VectorAssembler
from pyspark.ml.classification import LogisticRegression
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from ml.data import DATA_PATH, get_split, load_dataset
from ml.features import ENGINEERED, MODEL_NUMERIC, CATEGORICAL, RAW_NUMERIC, TARGET, add_engineered_features
from paths import BASE_DIR, REPORTS_DIR

PROCESSED_DIR = BASE_DIR / "data" / "processed"
CAP = 20.0


def engineer(df):
    """Spark version of ml.features.add_engineered_features (kept identical on purpose)."""
    income = F.greatest(F.col("monthly_income"), F.lit(1.0))
    new_emi = F.col("new_loan_amount") / F.greatest(F.col("loan_duration_months"), F.lit(1))
    return (
        df.withColumn("log_income", F.log1p(F.greatest(F.col("monthly_income"), F.lit(0.0))))
        .withColumn("loan_to_income", F.least(F.col("new_loan_amount") / (income * 12), F.lit(CAP)))
        .withColumn("new_emi_to_income", F.least(new_emi / income, F.lit(CAP)))
        .withColumn("total_emi_to_income", F.least((F.col("existing_emi") + new_emi) / income, F.lit(CAP)))
        .withColumn("late_ratio", F.col("late_payments") / (F.col("late_payments") + F.col("on_time_payments") + 1))
        .withColumn("savings_months", F.least(F.col("savings_balance") / income, F.lit(CAP * 5)))
        .withColumn("balance_months", F.least(F.col("bank_balance") / income, F.lit(CAP * 5)))
        .withColumn("employment_years_missing", F.col("employment_years").isNull().cast("int"))
        .withColumn("savings_balance_missing", F.col("savings_balance").isNull().cast("int"))
    )


def data_quality(sdf, n_rows: int) -> dict:
    nulls = sdf.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in sdf.columns]).first().asDict()
    checks = {
        "duplicate_customer_ids": n_rows - sdf.select("customer_id").distinct().count(),
        "cibil_out_of_300_900": sdf.filter((F.col("cibil_score") < 300) | (F.col("cibil_score") > 900)).count(),
        "utilization_out_of_0_1": sdf.filter((F.col("credit_utilization") < 0) | (F.col("credit_utilization") > 1)).count(),
        "employment_years_greater_than_age": sdf.filter(F.col("employment_years") > F.col("age")).count(),
        "negative_income_or_balance": sdf.filter(
            (F.col("monthly_income") < 0) | (F.col("bank_balance") < 0) | (F.col("savings_balance") < 0)).count(),
    }
    return {"rows": n_rows, "columns": len(sdf.columns),
            "null_counts": {k: int(v) for k, v in nulls.items() if v}, "checks": checks}


def group_stats(sdf) -> dict:
    banded = sdf.withColumn(
        "age_band",
        F.when(F.col("age") <= 30, "18-30").when(F.col("age") <= 40, "31-40")
        .when(F.col("age") <= 50, "41-50").otherwise("51+"),
    )
    out = {}
    for col in ("sex", "age_band", "employment_type", "loan_purpose"):
        rows = (banded.groupBy(col)
                .agg(F.count("*").alias("customers"),
                     F.round(F.avg(TARGET), 4).alias("good_credit_rate"),
                     F.round(F.avg("cibil_score"), 1).alias("avg_cibil"),
                     F.round(F.avg("monthly_income"), 0).alias("avg_income"))
                .orderBy(col).collect())
        out[col] = [r.asDict() for r in rows]
    return out


def feature_parity(sdf_features, pdf_raw: pd.DataFrame) -> dict:
    """Spark and pandas must produce identical engineered features."""
    spark_pdf = sdf_features.select("customer_id", *ENGINEERED).toPandas().set_index("customer_id")
    pandas_pdf = add_engineered_features(pdf_raw.set_index("customer_id"))[ENGINEERED]
    spark_pdf = spark_pdf.loc[pandas_pdf.index]
    worst = {c: float(np.nanmax(np.abs(spark_pdf[c].to_numpy(float) - pandas_pdf[c].to_numpy(float)))) for c in ENGINEERED}
    return {"max_abs_difference": worst, "identical": bool(max(worst.values()) < 1e-9)}


def spark_model(sdf_features, train_ids: list, test_ids: list) -> dict:
    numeric = MODEL_NUMERIC
    idx = [StringIndexer(inputCol=c, outputCol=f"{c}_idx", handleInvalid="keep") for c in CATEGORICAL]
    enc = OneHotEncoder(inputCols=[f"{c}_idx" for c in CATEGORICAL], outputCols=[f"{c}_ohe" for c in CATEGORICAL])
    imputed = [f"{c}_imp" for c in numeric]
    imputer = Imputer(strategy="median", inputCols=numeric, outputCols=imputed)
    assembler = VectorAssembler(inputCols=imputed + [f"{c}_ohe" for c in CATEGORICAL], outputCol="raw_features")
    scaler = StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True)

    train = sdf_features.filter(F.col("customer_id").isin(train_ids))
    test = sdf_features.filter(F.col("customer_id").isin(test_ids))
    n_train = train.count()
    # sklearn C = 0.3 on a summed loss  <->  Spark regParam on a mean loss
    reg = 1.0 / (0.3 * n_train)
    lr = LogisticRegression(labelCol=TARGET, featuresCol="features", regParam=reg,
                            elasticNetParam=0.0, maxIter=200, standardization=False)
    model = Pipeline(stages=[imputer, *idx, enc, assembler, scaler, lr]).fit(train)
    scored = model.transform(test)
    auc = BinaryClassificationEvaluator(labelCol=TARGET, metricName="areaUnderROC").evaluate(scored)
    acc = scored.filter(F.col("prediction") == F.col(TARGET)).count() / scored.count()
    return {"algorithm": "Spark MLlib LogisticRegression", "train_rows": n_train,
            "test_rows": scored.count(), "test_auc": round(auc, 4), "test_accuracy": round(acc, 4)}


def main():
    t0 = time.time()
    spark = (SparkSession.builder.master("local[1]").appName("CreditLensPipeline")
             .config("spark.ui.enabled", "false").config("spark.driver.memory", "1g")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    pdf = load_dataset()
    _, X_test, _, _, _, _ = get_split(pdf)
    test_ids = pdf.loc[X_test.index, "customer_id"].tolist()
    train_ids = pdf.loc[~pdf.index.isin(X_test.index), "customer_id"].tolist()

    sdf = spark.read.csv(str(DATA_PATH), header=True, inferSchema=True).cache()
    n = sdf.count()
    print(f"Loaded {n} rows in Spark {spark.version}")

    print("1. data quality"); dq = data_quality(sdf, n)
    print("2. features");     feats = engineer(sdf).cache()
    print("3. parity check"); parity = feature_parity(feats, pdf)
    print("4. group stats");  groups = group_stats(sdf)
    print("5. Spark MLlib model"); ml = spark_model(feats, train_ids, test_ids)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    feats.drop("sex", "age").toPandas().to_parquet(PROCESSED_DIR / "features.parquet", index=False)

    champion = {}
    mp = REPORTS_DIR / "metrics.json"
    if mp.exists():
        m = json.loads(mp.read_text())
        champion = {"algorithm": f"scikit-learn {m['metadata']['model_name']}",
                    "test_auc": round(m["metadata"]["test_metrics"]["roc_auc"], 4),
                    "test_accuracy": round(m["metadata"]["test_metrics"]["accuracy"], 4)}

    report = {"spark_version": spark.version, "runtime_seconds": round(time.time() - t0, 1),
              "data_quality": dq, "feature_parity": parity, "group_statistics": groups,
              "spark_model": ml, "sklearn_champion": champion,
              "parquet": str(PROCESSED_DIR / "features.parquet")}
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "spark_report.json").write_text(json.dumps(report, indent=2, default=str))

    print(f"\nSpark model  : AUC {ml['test_auc']}  accuracy {ml['test_accuracy']}")
    if champion:
        print(f"scikit-learn : AUC {champion['test_auc']}  accuracy {champion['test_accuracy']}")
    print(f"Feature parity with pandas: {'IDENTICAL' if parity['identical'] else 'DIFFERENT'}")
    print(f"Data quality: {dq['checks']}")
    print(f"Done in {time.time() - t0:.0f}s -> {REPORTS_DIR / 'spark_report.json'}")
    spark.stop()


if __name__ == "__main__":
    main()
