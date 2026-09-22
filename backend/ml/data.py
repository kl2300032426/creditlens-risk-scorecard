"""Data loading and validation for the training pipeline."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.features import (
    CATEGORICAL,
    ID_COLUMN,
    MODEL_INPUT_COLUMNS,
    PROTECTED_COLUMNS,
    TARGET,
)

from paths import DATA_PATH

# Fixed level order so one-hot columns are stable between training and serving.
CATEGORY_LEVELS = {
    "employment_type": ["business", "contract", "salaried", "self_employed"],
    "loan_purpose": [
        "business", "consumer", "education", "home",
        "home_improvement", "medical", "personal", "vehicle",
    ],
}


def load_dataset(path: Path = DATA_PATH) -> pd.DataFrame:
    """Load the CSV and run basic integrity checks. Fails loudly, never silently."""
    df = pd.read_csv(path)

    required = [ID_COLUMN, TARGET, *PROTECTED_COLUMNS, *MODEL_INPUT_COLUMNS]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    if df[ID_COLUMN].duplicated().any():
        raise ValueError("Duplicate customer_id values found in the dataset.")
    if not set(df[TARGET].unique()) <= {0, 1}:
        raise ValueError("Target column must only contain 0 and 1.")

    for col in CATEGORICAL:
        unknown = set(df[col].dropna().unique()) - set(CATEGORY_LEVELS[col])
        if unknown:
            raise ValueError(f"Unexpected values in '{col}': {sorted(unknown)}")

    return df


def split_xy(df: pd.DataFrame):
    """Return model inputs, the target, and the protected columns kept for auditing."""
    X = df[MODEL_INPUT_COLUMNS].copy()
    y = df[TARGET].astype(int)
    protected = df[PROTECTED_COLUMNS].copy()
    return X, y, protected


SEED = 42
TEST_SIZE = 0.20


def get_split(df: pd.DataFrame | None = None):
    """The one train/test split used by training, evaluation and fairness audit."""
    from sklearn.model_selection import train_test_split

    df = load_dataset() if df is None else df
    X, y, protected = split_xy(df)
    return train_test_split(
        X, y, protected, test_size=TEST_SIZE, random_state=SEED, stratify=y
    )
