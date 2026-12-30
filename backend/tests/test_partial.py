"""Partial payments, the shortfall breakdown, and money invariants (allocation itself unchanged)."""
import json
import random
from datetime import date, timedelta
from decimal import Decimal as D

from rest_framework.test import APIClient

from planner.engine import Card, Loan, PlanInput, UnpaidItem, build_plan
from planner.serializers import plan_to_dict

TODAY = date(2027, 1, 5)


def bank_case(cash="35000"):
    """HDFC/ICICI/SBI: ₹13,500 overdue + ₹25,700 EMIs and minimum dues = ₹39,200 due, ₹35,000 cash."""
    return PlanInput(
        today=TODAY, cash_available=D(cash),
        cards=[
            Card("HDFC Regalia", D(100000), D(60000), D(7200), D(4000), date(2027, 1, 15),
                 date(2027, 1, 25), D(36), date(2026, 12, 6)),
            Card("ICICI Amazon Pay", D(50000), D(30000), D(2600), D(3000), date(2027, 1, 25),
                 date(2027, 2, 4), D(40), date(2026, 12, 10)),
            Card("SBI Card", D(40000), D(15000), D(1900), D(0), date(2027, 1, 28),
                 date(2027, 2, 7), D(42)),
        ],
        loans=[
            Loan("SBI Personal Loan", D(6500), D(6500), date(2027, 1, 10), D(15), date(2026, 12, 10)),
            Loan("HDFC Car Loan", D(7500), D(0), date(2027, 1, 12), D(10)),
        ])


def by_account(plan, kind):
    return {a.account: a for a in plan.actions if a.type == kind}


# ------------------------------------------------------------ the HDFC/ICICI/SBI case

def test_bank_case_totals_and_unpaid_items():
    plan = build_plan(bank_case())
    due = sum((a.amount_due for a in plan.actions if a.amount_due is not None), D(0)) \
        + sum((u.unpaid for u in plan.unpaid if u.paid == 0), D(0))
    assert due == D(39200)
    assert plan.allocated == D(35000) and plan.unallocated == 0 and plan.shortfall == D(4200)
    assert plan.unpaid == [
        UnpaidItem("ICICI Amazon Pay", "card", "minimum due", D(2600), D(300), D(2300), date(2027, 1, 25)),
        UnpaidItem("SBI Card", "card", "minimum due", D(1900), D(0), D(1900), date(2027, 1, 28)),
    ]


def test_bank_case_allocation_is_unchanged():
    # Overdue oldest first, then dues by date; same amounts and order as before this change.
    plan = build_plan(bank_case())
    assert [(a.type, a.account, a.amount) for a in plan.actions] == [
        ("pay_overdue", "HDFC Regalia", D(4000)),
        ("pay_overdue", "ICICI Amazon Pay", D(3000)),
        ("pay_overdue", "SBI Personal Loan", D(6500)),
        ("pay_due", "SBI Personal Loan", D(6500)),
        ("pay_due", "HDFC Car Loan", D(7500)),
        ("pay_due", "HDFC Regalia", D(7200)),
        ("pay_due", "ICICI Amazon Pay", D(300)),
        ("contact_lender", None, D(4200)),
    ]


def test_bank_case_partial_wording():
    icici = by_account(build_plan(bank_case()), "pay_due")["ICICI Amazon Pay"]
    assert icici.title == "Pay ₹300 of the ₹2,600 minimum due on ICICI Amazon Pay"
    assert icici.reason == ("₹2,300 is still unpaid, so this may still be reported as missed. "
                            "Call the lender before 25 Jan.")
    assert icici.amount_due == D(2600) and icici.account_type == "card"


def test_bank_case_lender_step_lists_each_unpaid_item():
    lender = next(a for a in build_plan(bank_case()).actions if a.type == "contact_lender")
    assert lender.amount == D(4200)
    assert lender.reason.startswith(
        "Still unpaid after this plan: ₹2,300 minimum due on ICICI Amazon Pay (due 25 Jan); "
        "₹1,900 minimum due on SBI Card (due 28 Jan).")


def test_bank_case_api_shape():
    body = json.loads(json.dumps(plan_to_dict(build_plan(bank_case()))))
    assert body["shortfall"] == "4200.00"
    assert body["unpaid"][0] == {"account": "ICICI Amazon Pay", "account_type": "card",
                                 "kind": "minimum due", "amount_due": "2600.00", "paid": "300.00",
                                 "unpaid": "2300.00", "due_date": "2027-01-25"}
    icici = next(a for a in body["actions"] if a["account"] == "ICICI Amazon Pay" and a["type"] == "pay_due")
    assert icici["amount_due"] == "2600.00"


def test_bank_case_explain_round_trip_is_accepted():
    plan = plan_to_dict(build_plan(bank_case()))
    res = APIClient().post("/api/explain", {"plan": json.loads(json.dumps(plan)), "language": "en"},
                           format="json")
    assert res.status_code == 200 and res.json()["source"] == "template"


# ------------------------------------------------------------ partial / full wording

def test_partial_overdue_wording():
    plan = build_plan(bank_case(cash="5000"))
    hdfc, icici = by_account(plan, "pay_overdue")["HDFC Regalia"], by_account(plan, "pay_overdue")["ICICI Amazon Pay"]
    assert hdfc.title == "Clear ₹4,000 overdue on HDFC Regalia"
    assert icici.title == "Clear ₹1,000 of the ₹3,000 overdue on ICICI Amazon Pay"
    assert icici.reason == ("₹2,000 is still overdue, so this may still be reported as a missed "
                            "payment. Call the lender today.")
    assert plan.unpaid[0] == UnpaidItem("ICICI Amazon Pay", "card", "overdue", D(3000), D(1000),
                                        D(2000), TODAY)
    lender = next(a for a in plan.actions if a.type == "contact_lender")
    assert "₹2,000 overdue on ICICI Amazon Pay (already late)" in lender.reason


def test_full_overdue_wording():
    hdfc = by_account(build_plan(bank_case()), "pay_overdue")["HDFC Regalia"]
    assert hdfc.reason == ("This is already late. Paying it today helps avoid a longer delay "
                           "being reported; payment history matters most.")


def test_partial_due_already_past_says_today():
    loans = [Loan("Gold Loan", D(9000), D(0), TODAY - timedelta(days=2), D(12))]
    plan = build_plan(PlanInput(today=TODAY, cash_available=D(4000), loans=loans))
    step = plan.actions[0]
    assert step.title == "Pay ₹4,000 of the ₹9,000 EMI on Gold Loan"
    assert step.reason.endswith("Call the lender today.") and step.do_by_date == TODAY


# ------------------------------------------------------------ seeded random invariants

PREVENTS = ("keeps this account from being reported", "prevents", "stops it being reported")


def random_input(rng):
    def money(hi):
        return D(rng.choice([0, 0, rng.randint(0, hi)]))
    def day(lo, hi):
        return TODAY + timedelta(days=rng.randint(lo, hi))
    cards = []
    for i in range(rng.randint(0, 4)):
        limit = D(rng.choice([0, 20000, 50000, 100000, 300000]))
        cards.append(Card(f"Card {chr(65 + i)}", limit, money(int(limit) or 30000), money(8000),
                          money(10000), day(-5, 30), day(-3, 30), D(rng.randint(12, 45)),
                          day(-200, 0) if rng.random() < 0.5 else None))
    loans = [Loan(f"Loan {chr(65 + i)}", money(20000), money(20000), day(-5, 30),
                  D(rng.randint(8, 24)), day(-200, 0) if rng.random() < 0.5 else None)
             for i in range(rng.randint(0, 3))]
    return PlanInput(today=TODAY, cash_available=money(150000), cards=cards, loans=loans,
                     applications_last_6_months=rng.randint(0, 5))


def test_seeded_random_money_invariants():
    rng = random.Random(20270107)
    for _ in range(2000):
        inp = random_input(rng)
        plan = build_plan(inp)
        assert plan.allocated + plan.unallocated == inp.cash_available
        assert plan.shortfall == sum((u.unpaid for u in plan.unpaid), D(0))
        paid = sum((a.amount for a in plan.actions
                    if a.type in ("pay_overdue", "pay_due", "reduce_utilisation")), D(0))
        assert paid == plan.allocated
        leftover = [a.amount for a in plan.actions if a.type == "use_leftover"]
        assert sum(leftover, D(0)) in (plan.unallocated, D(0))
        for u in plan.unpaid:
            assert u.unpaid == u.amount_due - u.paid > 0
        for a in plan.actions:
            if a.amount_due is not None:
                assert 0 < a.amount <= a.amount_due
                if a.amount < a.amount_due:
                    assert " of the " in a.title and "may still be reported" in a.reason
                    assert not any(p in a.reason for p in PREVENTS)
        if plan.shortfall > 0:
            lender = next(a for a in plan.actions if a.type == "contact_lender")
            assert lender.amount == plan.shortfall
            assert all(u.account in lender.reason for u in plan.unpaid)
        else:
            assert plan.unpaid == [] and all(a.type != "contact_lender" for a in plan.actions)
