"""Tests for the pure-Python planning engine (planner/engine.py)."""
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from planner.engine import Card, Loan, PlanInput, build_plan

D = Decimal
TODAY = date(2027, 1, 5)


def card(name, balance, limit, rate="36", minimum_due="0", overdue="0",
         due=date(2027, 2, 5), statement=date(2027, 1, 20), since=None):
    return Card(
        name=name, limit=D(limit), balance=D(balance), minimum_due=D(minimum_due),
        overdue_amount=D(overdue), due_date=due, statement_date=statement,
        interest_rate=D(rate), overdue_since=since,
    )


def loan(name, emi="0", overdue="0", due=date(2027, 1, 10), rate="14", since=None):
    return Loan(name=name, emi=D(emi), overdue_amount=D(overdue), due_date=due,
                interest_rate=D(rate), overdue_since=since)


def base_cards():
    # A: 90%, B: 40%, C: 20%. Overall 1,05,000 / 2,50,000 = 42%.
    return [
        card("Card A", "45000", "50000", rate="36"),
        card("Card B", "40000", "100000", rate="42"),
        card("Card C", "20000", "100000", rate="30"),
    ]


def plan_for(cash, cards=None, loans=None, apps=0, issues=None, today=TODAY):
    return build_plan(PlanInput(
        today=today, cash_available=D(cash),
        cards=base_cards() if cards is None else cards,
        loans=loans or [], applications_last_6_months=apps,
        report_issues=issues or [],
    ))


def payments(plan):
    """{account: total amount} over payment actions only."""
    out = {}
    for a in plan.actions:
        if a.type in ("pay_overdue", "pay_due", "reduce_utilisation"):
            out[a.account] = out.get(a.account, D(0)) + a.amount
    return out


def action(plan, type_, account=None):
    matches = [a for a in plan.actions if a.type == type_ and (account is None or a.account == account)]
    assert matches, f"no {type_} action for {account}"
    return matches[0]


# ---------------------------------------------------------------- required tests

def test_20k_goes_to_card_a_90_to_50():
    plan = plan_for("20000")
    assert payments(plan) == {"Card A": D("20000")}
    a = action(plan, "reduce_utilisation", "Card A")
    assert a.utilisation_before == D("90.0")
    assert a.utilisation_after == D("50.0")
    assert plan.overall_utilisation_before == D("42.0")
    assert plan.overall_utilisation_after == D("34.0")
    assert plan.unallocated == 0 and plan.shortfall == 0


def test_30k_takes_card_a_to_30():
    plan = plan_for("30000")
    assert payments(plan) == {"Card A": D("30000")}
    assert action(plan, "reduce_utilisation", "Card A").utilisation_after == D("30.0")
    assert plan.overall_utilisation_after == D("30.0")


def test_40k_splits_30k_a_and_10k_b():
    plan = plan_for("40000")
    assert payments(plan) == {"Card A": D("30000"), "Card B": D("10000")}
    util = [a for a in plan.actions if a.type == "reduce_utilisation"]
    assert [a.account for a in util] == ["Card A", "Card B"]
    assert plan.overall_utilisation_after == D("26.0")


def test_10k_with_8k_overdue_loan():
    plan = plan_for("10000", loans=[loan("Bike loan", overdue="8000")])
    assert payments(plan) == {"Bike loan": D("8000"), "Card A": D("2000")}
    assert plan.actions[0].type == "pay_overdue"
    assert plan.actions[0].account == "Bike loan"
    assert action(plan, "reduce_utilisation", "Card A").utilisation_after == D("86.0")


def test_5k_with_8k_overdue_loan_has_shortfall():
    plan = plan_for("5000", loans=[loan("Bike loan", overdue="8000")])
    assert payments(plan) == {"Bike loan": D("5000")}
    assert plan.shortfall == D("3000")
    assert action(plan, "contact_lender").impact == "High"
    assert not [a for a in plan.actions if a.type == "reduce_utilisation"]


# ---------------------------------------------------------------- allocation rules

def test_payments_to_card_reduce_its_balance():
    cards = [card("Card A", "45000", "50000", minimum_due="5000")]
    plan = plan_for("5000", cards=cards)
    a = action(plan, "pay_due", "Card A")
    assert a.amount == D("5000")
    assert a.utilisation_before == D("90.0") and a.utilisation_after == D("80.0")


def test_never_pay_more_than_card_balance():
    cards = [card("Card A", "3000", "50000", overdue="5000", minimum_due="2000")]
    plan = plan_for("20000", cards=cards)
    assert payments(plan) == {"Card A": D("3000")}
    assert plan.unallocated == D("17000")


def test_never_allocate_more_than_cash():
    for cash in ["0", "1", "7499", "20000", "1000000"]:
        plan = plan_for(cash, loans=[loan("L", emi="5000", overdue="3000")])
        assert plan.allocated <= D(cash)
        assert plan.allocated + plan.unallocated == D(cash)


def test_overdue_paid_oldest_due_date_first():
    loans = [loan("Newer", overdue="1000", due=date(2027, 1, 3)),
             loan("Older", overdue="1000", due=date(2026, 12, 1))]
    plan = plan_for("1500", cards=[], loans=loans)
    assert [(a.account, a.amount) for a in plan.actions if a.type == "pay_overdue"] == \
        [("Older", D("1000")), ("Newer", D("500"))]


def test_overdue_since_beats_due_date_when_orders_disagree():
    # By due_date "Phone" looks older; by overdue_since "Car" has been late longer.
    loans = [loan("Phone", overdue="1000", due=date(2026, 11, 1), since=date(2026, 12, 20)),
             loan("Car", overdue="1000", due=date(2026, 12, 15), since=date(2026, 10, 1))]
    plan = plan_for("1500", cards=[], loans=loans)
    assert [(a.account, a.amount) for a in plan.actions if a.type == "pay_overdue"] == \
        [("Car", D("1000")), ("Phone", D("500"))]


def test_missing_overdue_since_goes_after_dated_accounts():
    loans = [loan("Undated", overdue="1000", due=date(2026, 6, 1)),
             loan("Dated", overdue="1000", due=date(2027, 1, 1), since=date(2026, 12, 30))]
    cards = [card("Card A", "5000", "50000", overdue="1000", due=date(2026, 9, 1))]
    plan = plan_for("10000", cards=cards, loans=loans)
    assert [a.account for a in plan.actions if a.type == "pay_overdue"] == \
        ["Dated", "Undated", "Card A"]


def test_overdue_since_orders_diagnosis_too():
    loans = [loan("Phone", overdue="1000", due=date(2026, 11, 1), since=date(2026, 12, 20)),
             loan("Car", overdue="1000", due=date(2026, 12, 15), since=date(2026, 10, 1))]
    overdue = [d for d in plan_for("0", cards=[], loans=loans).diagnosis if d.code == "overdue"]
    assert "Car" in overdue[0].issue and "Phone" in overdue[1].issue


def test_future_overdue_since_rejected():
    with pytest.raises(ValueError):
        plan_for("1000", cards=[], loans=[loan("L", overdue="100", since=date(2027, 1, 6))])
    with pytest.raises(ValueError):
        plan_for("1000", cards=[card("C", "100", "1000", overdue="100", since=date(2027, 2, 1))])
    # today itself is allowed
    plan_for("1000", cards=[], loans=[loan("L", overdue="100", since=TODAY)])


def test_dues_paid_earliest_due_date_first_after_overdue():
    cards = [card("Card A", "10000", "50000", minimum_due="2000", due=date(2027, 1, 25))]
    loans = [loan("Home", emi="3000", due=date(2027, 1, 10)),
             loan("Car", overdue="1000", due=date(2026, 12, 10))]
    plan = plan_for("6000", cards=cards, loans=loans)
    paid = [(a.type, a.account) for a in plan.actions if a.amount]
    assert paid[:3] == [("pay_overdue", "Car"), ("pay_due", "Home"), ("pay_due", "Card A")]


def test_shortfall_when_dues_not_covered():
    loans = [loan("Home", emi="10000")]
    plan = plan_for("4000", cards=[], loans=loans)
    assert plan.shortfall == D("6000")
    assert "before" in action(plan, "contact_lender").reason.lower()


def test_utilisation_tie_broken_by_higher_interest():
    cards = [card("Low rate", "40000", "50000", rate="20"),
             card("High rate", "40000", "50000", rate="40")]
    plan = plan_for("1000", cards=cards)
    assert payments(plan) == {"High rate": D("1000")}


def test_tradeoff_note_when_util_card_is_not_highest_interest():
    plan = plan_for("20000")  # A is chosen, B has the highest rate
    assert any("Card B" in n and "Card A" in n for n in plan.notes)


def test_no_tradeoff_note_when_same_card():
    cards = [card("Card A", "45000", "50000", rate="45"), card("Card B", "1000", "50000", rate="20")]
    assert plan_for("5000", cards=cards).notes == []


def test_leftover_is_unallocated_with_suggestion():
    cards = [card("Card A", "10000", "100000", rate="20"), card("Card B", "5000", "100000", rate="40")]
    plan = plan_for("8000", cards=cards)
    assert plan.unallocated == D("8000")
    left = action(plan, "use_leftover")
    assert left.amount == D("8000") and "Card B" in left.reason


# ---------------------------------------------------------------- edge cases

def test_no_cards_no_loans():
    plan = plan_for("10000", cards=[])
    assert payments(plan) == {}
    assert plan.unallocated == D("10000")
    assert plan.overall_utilisation_before is None
    assert "buffer" in action(plan, "use_leftover").reason.lower()


def test_no_cash():
    plan = plan_for("0")
    assert payments(plan) == {}
    assert plan.allocated == 0 and plan.unallocated == 0 and plan.shortfall == 0
    assert plan.overall_utilisation_after == plan.overall_utilisation_before


def test_no_cash_with_dues_shows_shortfall():
    plan = plan_for("0", cards=[card("Card A", "10000", "50000", minimum_due="1000")])
    assert plan.shortfall == D("1000")


def test_zero_limit_card_is_safe():
    cards = [card("No limit", "5000", "0"), card("Card A", "45000", "50000")]
    plan = plan_for("5000", cards=cards)
    assert payments(plan) == {"Card A": D("5000")}
    assert any(d.code == "zero_limit" for d in plan.diagnosis)


def test_zero_balance_card_gets_nothing():
    plan = plan_for("5000", cards=[card("Empty", "0", "50000")])
    assert payments(plan) == {}
    assert plan.overall_utilisation_before == D("0.0")


def test_negative_input_rejected():
    with pytest.raises(ValueError):
        plan_for("-1")
    with pytest.raises(ValueError):
        plan_for("100", cards=[card("Bad", "-5", "100")])


def test_deterministic():
    assert plan_for("40000") == plan_for("40000")


def test_ranks_are_consecutive():
    plan = plan_for("40000", apps=4, issues=["Unknown loan on report"])
    assert [a.rank for a in plan.actions] == list(range(1, len(plan.actions) + 1))


# ---------------------------------------------------------------- non-payment actions

def test_pause_applications_at_three():
    assert action(plan_for("0", apps=3), "pause_applications")
    assert not [a for a in plan_for("0", apps=2).actions if a.type == "pause_applications"]


def test_one_dispute_per_report_issue():
    plan = plan_for("0", issues=["Closed loan shown as active", "Late payment I did not make"])
    disputes = [a for a in plan.actions if a.type == "raise_dispute"]
    assert len(disputes) == 2
    assert "Closed loan shown as active" in disputes[0].title + disputes[0].reason


# ---------------------------------------------------------------- dates

def test_util_payment_due_before_statement_date():
    cards = [card("Card A", "45000", "50000", statement=date(2027, 1, 20))]
    a = action(plan_for("5000", cards=cards), "reduce_utilisation")
    assert TODAY <= a.do_by_date < date(2027, 1, 20)


def test_util_payment_today_when_statement_too_close():
    cards = [card("Card A", "45000", "50000", statement=date(2027, 1, 6))]
    assert action(plan_for("5000", cards=cards), "reduce_utilisation").do_by_date == TODAY


def test_past_statement_date_rolls_to_next_month():
    cards = [card("Card A", "45000", "50000", statement=date(2026, 12, 15))]
    d = action(plan_for("5000", cards=cards), "reduce_utilisation").do_by_date
    assert TODAY <= d < date(2027, 1, 15)
    assert d > date(2027, 1, 10)  # aimed at the 15 Jan statement, not "today"


def test_overdue_due_today_and_dues_by_due_date():
    cards = [card("Card A", "10000", "50000", minimum_due="1000", due=date(2027, 1, 25))]
    loans = [loan("Car", overdue="1000", due=date(2026, 12, 10))]
    plan = plan_for("5000", cards=cards, loans=loans)
    assert action(plan, "pay_overdue").do_by_date == TODAY
    assert action(plan, "pay_due").do_by_date == date(2027, 1, 25)


def test_dates_follow_injected_today():
    later = date(2027, 3, 1)
    plan = plan_for("1000", loans=[loan("Car", overdue="1000")], today=later)
    assert action(plan, "pay_overdue").do_by_date == later


def test_engine_never_reads_system_clock():
    src = (Path(__file__).parent.parent / "planner" / "engine.py").read_text(encoding="utf-8")
    for banned in ("date.today", "datetime.now", "datetime.today", "time.time", "django"):
        assert banned not in src


# ---------------------------------------------------------------- diagnosis

def test_diagnosis_ordered_by_severity():
    plan = plan_for("5000", loans=[loan("Car", overdue="8000")], apps=4,
                    issues=["Wrong address"])
    order = {"High": 0, "Medium": 1, "Low": 2}
    sev = [order[d.severity] for d in plan.diagnosis]
    assert sev == sorted(sev)
    assert plan.diagnosis[0].code == "overdue"
    codes = {d.code for d in plan.diagnosis}
    assert {"overdue", "shortfall", "high_utilisation", "many_applications", "report_issue"} <= codes
    assert all(d.reason for d in plan.diagnosis)


def test_diagnosis_lists_worst_card_first():
    util = [d for d in plan_for("0").diagnosis if d.code == "high_utilisation"]
    assert util[0].issue == "Card A is 90% used"  # no trailing ".0" in text


def test_clean_profile_has_empty_diagnosis():
    plan = plan_for("1000", cards=[card("Card A", "1000", "50000")])
    assert plan.diagnosis == []


# ---------------------------------------------------------------- overall usage severity

def _overall_item(balance, limit="100000"):
    plan = plan_for("0", cards=[card("Only card", balance, limit)])
    items = [d for d in plan.diagnosis if d.code == "overall_utilisation"]
    return items[0] if items else None


def test_overall_usage_above_50_is_high():
    item = _overall_item("50100")
    assert item.severity == "High" and item.issue == "Overall card usage is 50.1%"
    assert _overall_item("90000").severity == "High"


def test_overall_usage_exactly_50_is_medium():
    assert _overall_item("50000").severity == "Medium"


def test_overall_usage_between_30_and_50_is_medium():
    assert _overall_item("42000").severity == "Medium"
    assert _overall_item("30100").severity == "Medium"


def test_overall_usage_rule_uses_the_shown_percentage():
    # 50.04% is shown as 50% -> Medium; 30.04% is shown as 30% -> no issue. The label never
    # contradicts the number the user reads.
    assert _overall_item("50040").severity == "Medium"
    assert _overall_item("30040") is None


def test_overall_usage_at_or_below_30_is_not_an_issue():
    assert _overall_item("30000") is None
    assert _overall_item("10000") is None


def test_base_cards_overall_42_percent_is_medium():
    item = [d for d in plan_for("0").diagnosis if d.code == "overall_utilisation"][0]
    assert item.issue == "Overall card usage is 42%" and item.severity == "Medium"


def test_overall_usage_high_sorts_before_medium_items():
    # 2 cards at 60% overall: the overall item is High and comes before Medium items.
    plan = plan_for("0", cards=[card("P", "60000", "100000"), card("Q", "60000", "100000")], apps=4)
    sev = {d.code: d.severity for d in plan.diagnosis}
    assert sev["overall_utilisation"] == "High" and sev["many_applications"] == "Medium"
    codes = [d.code for d in plan.diagnosis]
    assert codes.index("overall_utilisation") < codes.index("many_applications")
