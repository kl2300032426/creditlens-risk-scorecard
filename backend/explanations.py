"""
Plain-language explanations and advice built from the model's own SHAP values.

The old version chose its wording from fixed thresholds and ignored what the
model actually did, so it could say "healthy range" for a factor the model was
penalising. Here the wording follows the SHAP direction first, and the
customer's own numbers are put into the sentence.
"""

from __future__ import annotations


def rupees(value) -> str:
    return f"₹{float(value):,.0f}"


def pct(value) -> str:
    return f"{float(value) * 100:.0f}%"


# label, helps(d), hurts(d), tip(d) (tip None = nothing the customer can act on)
FACTORS = {
    "cibil_score": (
        "CIBIL score",
        lambda d: f"Your CIBIL score of {d['cibil_score']} supports your application.",
        lambda d: f"Your CIBIL score of {d['cibil_score']} is holding your profile back. Scores above 750 help most.",
        lambda d: "Pay every EMI and credit-card bill on time. This is the fastest way to raise your CIBIL score.",
    ),
    "income": (
        "Monthly income",
        lambda d: f"Your monthly income of {rupees(d['monthly_income'])} gives you room to repay.",
        lambda d: f"Your monthly income of {rupees(d['monthly_income'])} is low for the risk in this application.",
        lambda d: "A higher or documented income, or a co-applicant with income, would strengthen the application.",
    ),
    "employment_years": (
        "Employment stability",
        lambda d: f"{d['employment_years']:g} years of work history shows a stable income.",
        lambda d: f"Only {d['employment_years']:g} years of work history. Lenders like to see a longer record.",
        lambda d: "A longer, steady work record will help over time.",
    ),
    "employment_type": (
        "Employment type",
        lambda d: f"Your employment type ({d['employment_type'].replace('_', ' ')}) is seen as stable.",
        lambda d: f"Your employment type ({d['employment_type'].replace('_', ' ')}) is seen as less predictable.",
        None,
    ),
    "past_loans": (
        "Loan history",
        lambda d: f"You have {d['past_loans']} past loan(s) on record, which builds a repayment history.",
        lambda d: f"A short loan history ({d['past_loans']} past loan(s)) gives the lender less to go on.",
        None,
    ),
    "on_time_payments": (
        "On-time payments",
        lambda d: f"{d['on_time_payments']} on-time payments show good repayment habits.",
        lambda d: f"Only {d['on_time_payments']} on-time payments on record.",
        lambda d: "Keep paying on time. Each on-time payment adds to your record.",
    ),
    "late_payments": (
        "Late payments",
        lambda d: "Few or no late payments in your history." if d["late_payments"] == 0
        else f"Your {d['late_payments']} late payment(s) are small compared with your on-time record.",
        lambda d: f"{d['late_payments']} late payment(s) on record are lowering your score.",
        lambda d: "Avoid any new late payments. Set up auto-pay so no EMI is missed.",
    ),
    "defaults": (
        "Loan defaults",
        lambda d: "You have no recorded loan defaults.",
        lambda d: f"{d['defaults']} recorded default(s) raise the risk a lot.",
        lambda d: "Settle any defaulted accounts and get a no-dues certificate from the lender.",
    ),
    "existing_loans": (
        "Existing loans",
        lambda d: f"Only {d['existing_loans']} active loan(s), which keeps your debt manageable.",
        lambda d: f"{d['existing_loans']} active loan(s) add to your debt load.",
        lambda d: "Close or pay down one active loan before taking on new credit.",
    ),
    "existing_emi": (
        "Existing EMI",
        lambda d: f"Your current EMIs ({rupees(d['existing_emi'])}/month) are comfortable for your income.",
        lambda d: f"Your current EMIs ({rupees(d['existing_emi'])}/month) take a large share of your income.",
        lambda d: "Reduce existing EMIs, for example by prepaying the smallest loan.",
    ),
    "credit_utilization": (
        "Credit utilization",
        lambda d: f"You use {pct(d['credit_utilization'])} of your credit limit, which is healthy.",
        lambda d: f"You use {pct(d['credit_utilization'])} of your credit limit. Below 30% is better.",
        lambda d: "Pay down card balances so you use less than 30% of your limit.",
    ),
    "dti_ratio": (
        "Debt-to-income ratio",
        lambda d: f"Debt takes {pct(d['dti_ratio'])} of your income, which is manageable.",
        lambda d: f"Debt takes {pct(d['dti_ratio'])} of your income. That is a heavy burden.",
        lambda d: "Lower your debt or raise your income to bring debt-to-income below 40%.",
    ),
    "bank_balance": (
        "Bank balance",
        lambda d: f"Your bank balance of {rupees(d['bank_balance'])} is a good cushion.",
        lambda d: f"Your bank balance of {rupees(d['bank_balance'])} is small next to your income.",
        lambda d: "Keep a higher average balance in your main account.",
    ),
    "savings_balance": (
        "Savings",
        lambda d: f"Savings of {rupees(d['savings_balance'])} give you a safety net.",
        lambda d: f"Savings of {rupees(d['savings_balance'])} are low. Aim for 3 to 6 months of income.",
        lambda d: "Build savings worth at least 3 to 6 months of income.",
    ),
    "loan_size": (
        "Loan size",
        lambda d: f"The requested {rupees(d['new_loan_amount'])} is reasonable for your income.",
        lambda d: f"The requested {rupees(d['new_loan_amount'])} is large compared with your income.",
        lambda d: "Consider asking for a smaller loan amount or adding a co-applicant.",
    ),
    "loan_affordability": (
        "Loan affordability",
        lambda d: "The new EMI fits comfortably within your monthly income.",
        lambda d: "The new EMI plus your current EMIs would take a large share of your monthly income.",
        lambda d: "A longer tenure lowers the EMI, though it costs more interest overall.",
    ),
    "loan_purpose": (
        "Loan purpose",
        lambda d: f"A {d['loan_purpose'].replace('_', ' ')} loan is a lower-risk purpose.",
        lambda d: f"A {d['loan_purpose'].replace('_', ' ')} loan is a higher-risk purpose.",
        None,
    ),
    "verification": (
        "Verification checks",
        lambda d: "Your identity, address, employment and background checks are complete.",
        lambda d: "One or more verification checks are still missing.",
        lambda d: "Complete every pending verification (identity, address, employment, background).",
    ),
    "collateral": (
        "Collateral",
        lambda d: "Collateral lowers the lender's risk.",
        lambda d: "No collateral is offered, which raises the lender's risk.",
        lambda d: "Offering suitable collateral can improve the outcome.",
    ),
}

GENERIC_ADVICE = [
    "Keep paying every bill and EMI on time.",
    "Keep credit-card use below 30% of your limit.",
    "Avoid applying for several loans within a short time.",
    "Build savings worth 3 to 6 months of income.",
]


def build_explanations(data: dict, contributions: list[dict], limit: int = 8) -> list[dict]:
    """Top factors with the customer's own numbers, ordered by impact."""
    items = []
    for c in contributions[:limit]:
        spec = FACTORS.get(c["group"])
        if spec is None:
            continue
        label, helps, hurts, _ = spec
        reason = helps(data) if c["direction"] == "reduces_risk" else hurts(data)
        items.append({
            "feature": label,
            "impact": c["impact"],
            "direction": c["direction"],
            "reason": reason,
        })
    return items


def build_advice(data: dict, contributions: list[dict], limit: int = 5) -> list[str]:
    """Advice only for factors the model says are hurting, worst first."""
    advice = []
    for c in contributions:
        if c["direction"] != "increases_risk" or abs(c["impact"]) < 0.05:
            continue
        spec = FACTORS.get(c["group"])
        if spec is None or spec[3] is None:
            continue
        advice.append(spec[3](data))
        if len(advice) == limit:
            break
    return advice or GENERIC_ADVICE
