"""Absolute paths so every script works from any working directory."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "creditguard_synthetic_credit_risk_dataset.csv"
MODEL_PATH = BASE_DIR / "models" / "credit_risk_model.pkl"
REPORTS_DIR = BASE_DIR / "reports"
