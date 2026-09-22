import pytest

from ml.scorecard import emi_for, max_affordable_loan, recommend
from tests.conftest import BAD_CUSTOMER, GOOD_CUSTOMER, MODERATE_CUSTOMER, auth


def test_emi_formula():
    assert emi_for(120_000, 12, 0) == pytest.approx(10_000)
    assert emi_for(100_000, 12, 0.12) == pytest.approx(8_884.88, rel=1e-3)


def test_max_loan_matches_the_emi_limit():
    loan = max_affordable_loan(income=80_000, existing_emi=10_000, months=36)
    assert emi_for(loan, 36) + 10_000 == pytest.approx(0.45 * 80_000, rel=1e-6)
    assert max_affordable_loan(50_000, 30_000, 36) == 0  # EMIs already above the limit


def test_recommendation_rules():
    ok = recommend(0.90, income=100_000, existing_emi=5_000, amount=300_000, months=36)
    assert ok["action"] == "approve"

    big = recommend(0.90, income=40_000, existing_emi=8_000, amount=900_000, months=36)
    assert big["action"] == "approve_reduced"
    assert 0 < big["suggested_max_amount"] < big["requested_amount"]
    assert big["suggested_max_amount"] % 5_000 == 0

    stuck = recommend(0.90, income=40_000, existing_emi=20_000, amount=500_000, months=36)
    assert stuck["action"] == "review"

    assert recommend(0.50, 100_000, 5_000, 300_000, 36)["action"] == "review"
    assert recommend(0.10, 100_000, 5_000, 300_000, 36)["action"] == "decline"


def test_api_returns_a_recommendation(client, employee_token):
    good = client.post("/api/assessments", json=GOOD_CUSTOMER, headers=auth(employee_token)).get_json()
    bad = client.post("/api/assessments", json=BAD_CUSTOMER, headers=auth(employee_token)).get_json()
    assert good["recommendation"]["action"] == "approve"
    assert bad["recommendation"]["action"] == "decline"
    for r in (good, bad):
        assert {"label", "headline", "detail", "estimated_emi", "suggested_max_amount", "assumptions"} <= r["recommendation"].keys()


def test_history_can_be_filtered_by_recommendation(client, employee_token):
    for payload in (GOOD_CUSTOMER, BAD_CUSTOMER, MODERATE_CUSTOMER):
        client.post("/api/assessments", json=payload, headers=auth(employee_token))
    declined = client.get("/api/assessments?recommendation=decline", headers=auth(employee_token)).get_json()
    assert declined["total"] >= 1
    assert all(a["recommendation"] == "decline" for a in declined["assessments"])


def test_summary_counts(client, employee_token):
    empty = client.get("/api/assessments/summary", headers=auth(employee_token)).get_json()["summary"]
    assert empty["total"] == 0 and empty["average_score"] is None and len(empty["daily"]) == 30 and len(empty["monthly"]) == 6

    for payload in (GOOD_CUSTOMER, BAD_CUSTOMER):
        client.post("/api/assessments", json=payload, headers=auth(employee_token))
    s = client.get("/api/assessments/summary", headers=auth(employee_token)).get_json()["summary"]
    assert s["total"] == 2 and sum(s["by_recommendation"].values()) == 2
    assert s["approved"] == 1 and s["high_risk"] == 1 and s["average_loan"] > 0
    assert sum(d["count"] for d in s["daily"]) == 2 and sum(m["count"] for m in s["monthly"]) == 2
    assert len(s["recent"]) == 2 and s["changes_vs_previous_30_days"]["total"] is None
    assert s["recent"][0]["created_at"].endswith("Z")


def test_report_has_comparison_and_fairness(client, employee_token):
    r = client.get("/api/report", headers=auth(employee_token)).get_json()
    assert r["success"] and len(r["comparison"]) == 5
    assert sum(1 for m in r["comparison"] if m["champion"]) == 1
    assert set(r["fairness"]["attributes"]) == {"sex", "age_group"}


def test_summary_and_report_are_employee_only(client, customer_token):
    for path in ("/api/assessments/summary", "/api/report"):
        assert client.get(path, headers=auth(customer_token)).status_code == 403
        assert client.get(path).status_code == 401
