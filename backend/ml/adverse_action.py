"""Standardized adverse-action reason codes derived from SHAP contributions."""

from __future__ import annotations

# Business group -> (standardized code, human-readable adverse-action label)
REASON_CODE_MAP: dict[str, tuple[str, str]] = {
    "cibil_score": ("AA-01", "Credit bureau score below preferred lending threshold"),
    "late_payments": ("AA-02", "Recent or repeated late payment history"),
    "defaults": ("AA-03", "Prior loan default(s) on record"),
    "credit_utilization": ("AA-04", "High revolving credit utilization ratio"),
    "dti_ratio": ("AA-05", "High debt-to-income ratio"),
    "existing_emi": ("AA-06", "Existing monthly EMI obligations too high"),
    "existing_loans": ("AA-07", "Too many active loan obligations"),
    "loan_affordability": ("AA-08", "Requested loan EMI exceeds affordability limit"),
    "loan_size": ("AA-09", "Requested loan amount high relative to income"),
    "income": ("AA-10", "Monthly income insufficient for requested risk tier"),
    "savings_balance": ("AA-11", "Limited liquid savings reserve"),
    "bank_balance": ("AA-12", "Low average bank balance buffer"),
    "employment_years": ("AA-13", "Limited length of employment history"),
    "employment_type": ("AA-14", "Higher income variability for employment category"),
    "past_loans": ("AA-15", "Insufficient historical loan repayment record"),
    "on_time_payments": ("AA-16", "Insufficient count of on-time payments"),
    "verification": ("AA-17", "Incomplete KYC or employment verification flags"),
    "collateral": ("AA-18", "No collateral pledged for the requested facility"),
    "loan_purpose": ("AA-19", "Elevated portfolio risk for requested loan purpose"),
}


def build_adverse_action_codes(contributions: list[dict], action: str, limit: int = 4) -> list[dict]:
    """Return top adverse-action reason codes for non-approved recommendations."""
    if action == "approve":
        return []
    codes: list[dict] = []
    for item in contributions:
        if item.get("direction") != "increases_risk":
            continue
        group = item.get("group", "")
        code, label = REASON_CODE_MAP.get(group, ("AA-99", f"Elevated risk factor: {group}"))
        codes.append({
            "code": code,
            "feature_group": group,
            "reason": label,
            "impact": item.get("impact"),
        })
        if len(codes) >= limit:
            break
    if not codes and action == "approve_reduced":
        codes.append({
            "code": "AA-08",
            "feature_group": "loan_affordability",
            "reason": REASON_CODE_MAP["loan_affordability"][1],
            "impact": None,
        })
    return codes
