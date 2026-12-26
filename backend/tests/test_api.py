"""API tests: POST /api/plan and GET /api/profiles."""
import copy
from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from planner.profiles import build_profiles

DEMO_DAY = date(2027, 1, 7)


@pytest.fixture
def client():
    return APIClient()


def profile(pid, today=DEMO_DAY):
    return copy.deepcopy(next(p for p in build_profiles(today) if p["id"] == pid))


def post_plan(client, body):
    return client.post("/api/plan", body, format="json")


def valid_body():
    body = profile("maxed_out")["input"]
    body["today"] = DEMO_DAY.isoformat()
    return body


# ---------------------------------------------------------------- profiles endpoint

def test_profiles_endpoint_lists_three(client):
    res = client.get("/api/profiles")
    assert res.status_code == 200
    assert [p["id"] for p in res.json()] == ["maxed_out", "missed_emi", "too_many_applications"]
    for p in res.json():
        assert p["name"] and p["description"] and "input" in p


def test_maxed_out_has_minimum_dues_note():
    assert profile("maxed_out")["note"] == "Minimum dues already paid this month."


def test_missed_emi_profile_is_realistic():
    inp = profile("missed_emi")["input"]
    loan = inp["loans"][0]
    assert date.fromisoformat(loan["overdue_since"]) < DEMO_DAY
    assert float(loan["emi"]) > 0 and float(loan["overdue_amount"]) > 0
    assert all(float(c["minimum_due"]) > 0 for c in inp["cards"])


@pytest.mark.parametrize("today", [DEMO_DAY, date(2027, 3, 31), date(2026, 12, 26)])
def test_profile_dates_are_relative_to_today(today):
    for p in build_profiles(today):
        for acct in p["input"]["cards"] + p["input"]["loans"]:
            assert date.fromisoformat(acct["due_date"]) > today
            if "statement_date" in acct:
                assert date.fromisoformat(acct["statement_date"]) > today
            if acct.get("overdue_since"):
                assert date.fromisoformat(acct["overdue_since"]) <= today


def test_profiles_endpoint_uses_server_today(client):
    today = timezone.localdate()
    p = client.get("/api/profiles").json()[1]
    assert date.fromisoformat(p["input"]["loans"][0]["overdue_since"]) == today - timedelta(days=20)


# ---------------------------------------------------------------- plan for each profile

def test_plan_maxed_out(client):
    res = post_plan(client, valid_body())
    assert res.status_code == 200
    data = res.json()
    pay = [a for a in data["actions"] if a["type"] == "reduce_utilisation"]
    assert [(a["account"], a["amount"]) for a in pay] == [("Card A", "20000.00")]
    assert data["overall_utilisation_before"] == "42.0"
    assert data["overall_utilisation_after"] == "34.0"
    assert data["diagnosis"][0]["code"] == "high_utilisation"
    assert "estimates" in data["impact_note"]


def test_plan_missed_emi(client):
    body = profile("missed_emi")["input"]
    body["today"] = DEMO_DAY.isoformat()
    data = post_plan(client, body).json()
    first = data["actions"][0]
    assert (first["type"], first["account"], first["amount"]) == \
        ("pay_overdue", "Two-wheeler loan", "4200.00")
    assert first["do_by_date"] == DEMO_DAY.isoformat()
    assert [a["account"] for a in data["actions"] if a["type"] == "pay_due"] == \
        ["Two-wheeler loan", "Rewards card", "Fuel card"]
    assert data["shortfall"] == "0.00"
    assert data["diagnosis"][0]["code"] == "overdue"
    assert "(40% a year)" in data["notes"][0]


def test_plan_too_many_applications(client):
    body = profile("too_many_applications")["input"]
    body["today"] = DEMO_DAY.isoformat()
    data = post_plan(client, body).json()
    types = [a["type"] for a in data["actions"]]
    assert "pause_applications" in types and "raise_dispute" in types
    codes = [d["code"] for d in data["diagnosis"]]
    assert "many_applications" in codes and "report_issue" in codes


def test_plan_without_today_uses_server_date(client):
    body = profile("missed_emi", today=timezone.localdate())["input"]
    data = post_plan(client, body).json()
    assert data["today"] == timezone.localdate().isoformat()


def test_plan_response_shape(client):
    data = post_plan(client, valid_body()).json()
    assert set(data) >= {"today", "cash_available", "allocated", "unallocated", "shortfall",
                         "overall_utilisation_before", "overall_utilisation_after",
                         "actions", "diagnosis", "notes", "impact_note"}
    assert set(data["actions"][0]) >= {"rank", "type", "title", "amount", "do_by_date",
                                       "reason", "impact", "utilisation_before",
                                       "utilisation_after"}
    assert set(data["diagnosis"][0]) == {"code", "issue", "reason", "severity"}


def test_minimal_body_defaults(client):
    res = post_plan(client, {"cash_available": "5000", "today": "2027-01-07"})
    assert res.status_code == 200
    assert res.json()["unallocated"] == "5000.00"


def test_zero_limit_card_accepted(client):
    body = valid_body()
    body["cards"][0]["limit"] = "0"
    assert post_plan(client, body).status_code == 200


# ---------------------------------------------------------------- bad input

def errors_for(client, body):
    res = post_plan(client, body)
    assert res.status_code == 400, res.json()
    return res.json()


def test_missing_cash(client):
    body = valid_body()
    del body["cash_available"]
    assert errors_for(client, body)["cash_available"] == ["Enter the cash available this month."]


def test_negative_balance_points_at_field(client):
    body = valid_body()
    body["cards"][1]["balance"] = "-100"
    err = errors_for(client, body)
    assert err["cards"][1]["balance"] == ["The balance can't be negative."]
    assert err["cards"][0] == {}


def test_text_amount(client):
    body = valid_body()
    body["cash_available"] = "twenty thousand"
    assert "number of rupees" in errors_for(client, body)["cash_available"][0]


def test_bad_date(client):
    body = valid_body()
    body["cards"][0]["due_date"] = "07/01/2027"
    assert errors_for(client, body)["cards"][0]["due_date"] == ["Enter the due date as YYYY-MM-DD."]


def test_missing_card_fields(client):
    body = valid_body()
    body["cards"] = [{"name": "Card X"}]
    err = errors_for(client, body)["cards"][0]
    assert set(err) == {"limit", "balance", "due_date", "statement_date", "interest_rate"}


def test_blank_name(client):
    body = valid_body()
    body["cards"][0]["name"] = "  "
    assert "name" in errors_for(client, body)["cards"][0]


def test_duplicate_names(client):
    body = valid_body()
    body["loans"] = [{"name": "card a", "emi": "1000", "due_date": "2027-01-20",
                      "interest_rate": "12"}]
    err = errors_for(client, body)
    assert err["loans"][0]["name"] == ["Each card and loan needs a different name."]


def test_future_overdue_since(client):
    body = profile("missed_emi")["input"]
    body["today"] = DEMO_DAY.isoformat()
    body["loans"][0]["overdue_since"] = "2027-01-08"
    assert errors_for(client, body)["loans"][0]["overdue_since"] == \
        ["Overdue since can't be a future date."]


def test_interest_rate_out_of_range(client):
    body = valid_body()
    body["cards"][0]["interest_rate"] = "250"
    assert "100%" in errors_for(client, body)["cards"][0]["interest_rate"][0]


def test_negative_applications(client):
    body = valid_body()
    body["applications_last_6_months"] = -1
    assert "applications_last_6_months" in errors_for(client, body)


def test_report_issues_must_be_list(client):
    body = valid_body()
    body["report_issues"] = "wrong address"
    assert "report_issues" in errors_for(client, body)


def test_bad_today(client):
    body = valid_body()
    body["today"] = "tomorrow"
    assert "today" in errors_for(client, body)


def test_body_must_be_object(client):
    assert post_plan(client, ["not", "an", "object"]).status_code == 400


def test_malformed_json(client):
    res = client.post("/api/plan", "{not json", content_type="application/json")
    assert res.status_code == 400


def test_get_on_plan_not_allowed(client):
    assert client.get("/api/plan").status_code == 405


# ---------------------------------------------------------------- what-if requests (Phase 4)

def test_whatif_miss_emi_moves_money_to_cards(client):
    body = profile("missed_emi")["input"]
    body["today"] = DEMO_DAY.isoformat()
    base = post_plan(client, body).json()
    body["loans"][0]["emi"] = "0"  # the frontend's "Miss an EMI" toggle
    skipped = post_plan(client, body).json()
    assert not [a for a in skipped["actions"] if a["type"] == "pay_due" and a["account"] == "Two-wheeler loan"]
    assert skipped["actions"][0]["type"] == "pay_overdue"  # the old overdue is still paid first
    assert float(skipped["overall_utilisation_after"]) < float(base["overall_utilisation_after"])


def test_whatif_new_card_application_triggers_pause_advice(client):
    body = valid_body()
    body["applications_last_6_months"] = 2
    assert "pause_applications" not in [a["type"] for a in post_plan(client, body).json()["actions"]]
    body["applications_last_6_months"] = 3  # the frontend's "Apply for a new card" toggle
    assert "pause_applications" in [a["type"] for a in post_plan(client, body).json()["actions"]]


def test_whatif_cash_slider_changes_plan(client):
    body = valid_body()
    body["cash_available"] = "40000"
    data = post_plan(client, body).json()
    assert data["overall_utilisation_after"] == "26.0"
