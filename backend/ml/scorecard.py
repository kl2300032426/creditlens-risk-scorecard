"""
Turn a model probability into the numbers a lender actually works with.

* Probability of default (PD)  = 1 - P(good credit)
* CreditLens score (300-900)  = classic scorecard scaling of the odds
* Risk band                    = readable bucket of the PD

Scorecard scaling
-----------------
    score = BASE_SCORE + FACTOR * ln(odds_good)        FACTOR = PDO / ln(2)

With BASE_SCORE = 600 at 1:1 odds and PDO = 50, every 50 points doubles the
odds of being a good customer. Scores are clipped to 300-900, the same range
people know from CIBIL. This is a CreditLens score, not a CIBIL score.
"""

from __future__ import annotations

import math

SCORE_MIN = 300
SCORE_MAX = 900
BASE_SCORE = 600      # score at 1:1 good:bad odds
PDO = 50              # points to double the odds
FACTOR = PDO / math.log(2)

# (upper bound of PD, band name), checked in order.
RISK_BANDS = [
    (0.10, "Very Low"),
    (0.25, "Low"),
    (0.50, "Medium"),
    (0.75, "High"),
    (1.00, "Very High"),
]

DEFAULT_THRESHOLD = 0.50  # approve when P(good) >= threshold

# ---- Loan recommendation (business layer on top of the model) ----------------
APPROVE_AT = 0.65          # P(good) at or above this -> approve
REVIEW_AT = 0.40           # between REVIEW_AT and APPROVE_AT -> manual review
MAX_EMI_SHARE = 0.45       # all EMIs together may take at most 45% of monthly income
ASSUMED_ANNUAL_RATE = 0.11 # used only to estimate EMI and the largest affordable loan
ROUND_TO = 5_000


def raw_score(p_good: float) -> float:
    """Scorecard points before clipping to 300-900 (useful for measuring changes)."""
    p = min(max(float(p_good), 1e-6), 1 - 1e-6)
    return BASE_SCORE + FACTOR * math.log(p / (1 - p))


def to_score(p_good: float) -> int:
    return int(round(min(max(raw_score(p_good), SCORE_MIN), SCORE_MAX)))


def risk_band(p_default: float) -> str:
    for upper, name in RISK_BANDS:
        if p_default <= upper:
            return name
    return RISK_BANDS[-1][1]


def emi_for(amount: float, months: int, annual_rate: float = ASSUMED_ANNUAL_RATE) -> float:
    """Standard reducing-balance EMI."""
    r = annual_rate / 12
    if months <= 0:
        return 0.0
    if r == 0:
        return amount / months
    return amount * r * (1 + r) ** months / ((1 + r) ** months - 1)


def max_affordable_loan(income: float, existing_emi: float, months: int,
                        annual_rate: float = ASSUMED_ANNUAL_RATE) -> float:
    """Largest loan whose EMI keeps total EMIs within MAX_EMI_SHARE of income."""
    room = MAX_EMI_SHARE * income - existing_emi
    if room <= 0 or months <= 0:
        return 0.0
    r = annual_rate / 12
    if r == 0:
        return room * months
    return room * (1 - (1 + r) ** -months) / r


def recommend(p_good: float, income: float, existing_emi: float, amount: float, months: int) -> dict:
    """
    Turn the model probability and the affordability check into a clear action.

    approve          strong credit and the EMI fits within the income limit
    approve_reduced  strong credit, but the loan must be smaller to be affordable
    review           middle probability, or strong credit that cannot be made affordable
    decline          low probability
    """
    income = max(float(income), 1.0)
    new_emi = emi_for(amount, months)
    total_share = (existing_emi + new_emi) / income
    max_amount = int(max_affordable_loan(income, existing_emi, months) // ROUND_TO * ROUND_TO)
    affordable = total_share <= MAX_EMI_SHARE

    facts = {
        "requested_amount": round(float(amount)),
        "estimated_emi": round(new_emi),
        "emi_share_of_income": round(total_share, 3),
        "suggested_max_amount": max_amount,
        "assumptions": (f"Assumes {ASSUMED_ANNUAL_RATE:.0%} interest a year and that all EMIs together "
                        f"stay within {MAX_EMI_SHARE:.0%} of monthly income."),
    }

    if p_good >= APPROVE_AT and affordable:
        return {**facts, "action": "approve", "label": "Approve",
                "headline": "Strong credit profile and the loan is affordable.",
                "detail": "The model sees a low chance of default, and the EMI fits within the income limit."}
    if p_good >= APPROVE_AT and max_amount >= 0.25 * amount and max_amount >= ROUND_TO:
        return {**facts, "action": "approve_reduced", "label": "Approve a lower amount",
                "headline": f"Approve up to ₹{max_amount:,}.",
                "detail": "Credit risk is low, but the requested EMI would take too much of the monthly income."}
    if p_good >= APPROVE_AT:
        return {**facts, "action": "review", "label": "Manual review",
                "headline": "Credit is strong, but the loan is not affordable.",
                "detail": "Even a much smaller loan would strain the monthly income. An officer should look at this case."}
    if p_good >= REVIEW_AT:
        return {**facts, "action": "review", "label": "Manual review",
                "headline": "The result is close to the line.",
                "detail": "The model is not confident either way. An officer should check the details before deciding."}
    return {**facts, "action": "decline", "label": "Decline",
            "headline": "The chance of default is too high.",
            "detail": "The profile shows several risk signals. See the reasons and advice for what could change this."}


def scorecard_info() -> dict:
    return {
        "score_min": SCORE_MIN,
        "score_max": SCORE_MAX,
        "base_score": BASE_SCORE,
        "points_to_double_odds": PDO,
        "risk_bands": [{"max_pd": u, "name": n} for u, n in RISK_BANDS],
        "recommendation_rules": {
            "approve_at_good_probability": APPROVE_AT,
            "review_at_good_probability": REVIEW_AT,
            "max_emi_share_of_income": MAX_EMI_SHARE,
            "assumed_annual_rate": ASSUMED_ANNUAL_RATE,
        },
    }
