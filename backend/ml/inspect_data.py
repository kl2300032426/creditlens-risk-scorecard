"""Quick data-quality report.   Run from the backend folder:  python -m ml.inspect_data"""

import pandas as pd

from ml.data import load_dataset
from ml.features import TARGET


def main():
    df = load_dataset()
    print(f"Rows: {len(df)}   Columns: {df.shape[1]}")
    print("\nMissing values (only columns that have any):")
    missing = df.isna().sum()
    print(missing[missing > 0].to_string() or "none")
    print("\nTarget balance (1 = good credit, 0 = poor credit):")
    print(df[TARGET].value_counts(normalize=True).round(3).to_string())
    print("\nNumeric summary:")
    print(df.describe().T[["mean", "std", "min", "max"]].round(2).to_string())
    print("\nCorrelation with target (top 10):")
    corr = df.select_dtypes("number").corr()[TARGET].drop(TARGET)
    print(corr.reindex(corr.abs().sort_values(ascending=False).index).head(10).round(3).to_string())
    print("\nApproval-rate by sex (sanity check, should be similar):")
    print(df.groupby("sex")[TARGET].mean().round(3).to_string())


if __name__ == "__main__":
    pd.set_option("display.width", 120)
    main()
