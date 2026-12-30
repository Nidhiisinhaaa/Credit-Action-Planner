"""Credit Action Planner - planning engine.

Pure Python, deterministic, no framework imports, no system clock.
"today" is always passed in. All money is Decimal (rupees).

Allocation order:
  1. Overdue amounts, oldest overdue_since first; accounts without it follow,
     ordered by due_date.
  2. Current EMIs and minimum dues, earliest due date first.
  3. Card utilisation: highest-utilisation card down to the next threshold
     below it (75%, 50%, 30%), repeat until all cards <= 30% or cash runs out.
     Ties broken by higher interest rate, then input order.
  4. Leftover cash is returned as unallocated with a suggestion.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Optional

ZERO = Decimal("0")
THRESHOLDS = (Decimal("0.75"), Decimal("0.50"), Decimal("0.30"))
TARGET = THRESHOLDS[-1]
HALF = Decimal("0.50")  # overall usage above this is High severity
# Pay utilisation this many days before the statement date so it posts in time.
STATEMENT_BUFFER_DAYS = 2
MANY_APPLICATIONS = 3

HIGH, MEDIUM, LOW = "High", "Medium", "Low"
_SEVERITY_ORDER = {HIGH: 0, MEDIUM: 1, LOW: 2}


# --------------------------------------------------------------------- inputs

@dataclass(frozen=True)
class Card:
    name: str
    limit: Decimal
    balance: Decimal
    minimum_due: Decimal
    overdue_amount: Decimal
    due_date: date
    statement_date: date
    interest_rate: Decimal  # annual %, e.g. 36
    overdue_since: Optional[date] = None  # when the overdue amount first fell due


@dataclass(frozen=True)
class Loan:
    name: str
    emi: Decimal
    overdue_amount: Decimal
    due_date: date
    interest_rate: Decimal
    overdue_since: Optional[date] = None


@dataclass(frozen=True)
class PlanInput:
    today: date
    cash_available: Decimal
    cards: list[Card] = field(default_factory=list)
    loans: list[Loan] = field(default_factory=list)
    applications_last_6_months: int = 0
    report_issues: list[str] = field(default_factory=list)


# -------------------------------------------------------------------- outputs

@dataclass(frozen=True)
class Action:
    rank: int
    type: str  # pay_overdue | pay_due | reduce_utilisation | contact_lender |
    #            raise_dispute | pause_applications | use_leftover
    title: str
    amount: Optional[Decimal]
    do_by_date: Optional[date]
    reason: str
    impact: str  # High | Medium | Low - our own estimate, not a bureau figure
    account: Optional[str] = None
    utilisation_before: Optional[Decimal] = None  # percent, 1 dp
    utilisation_after: Optional[Decimal] = None
    account_type: Optional[str] = None  # card | loan
    amount_due: Optional[Decimal] = None  # overdue/EMI/minimum due: the full amount owed


@dataclass(frozen=True)
class UnpaidItem:
    """An overdue amount, EMI or minimum due that this month's cash does not fully cover."""
    account: str
    account_type: str  # card | loan
    kind: str  # overdue | minimum due | EMI
    amount_due: Decimal
    paid: Decimal
    unpaid: Decimal
    due_date: date  # today for overdue amounts (already late)


@dataclass(frozen=True)
class DiagnosisItem:
    code: str
    issue: str
    reason: str
    severity: str


@dataclass(frozen=True)
class Plan:
    today: date
    cash_available: Decimal
    allocated: Decimal
    unallocated: Decimal
    shortfall: Decimal
    overall_utilisation_before: Optional[Decimal]
    overall_utilisation_after: Optional[Decimal]
    actions: list[Action]
    diagnosis: list[DiagnosisItem]
    notes: list[str]
    unpaid: list[UnpaidItem] = field(default_factory=list)  # sum == shortfall


# -------------------------------------------------------------------- helpers

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def format_day(d: date) -> str:
    """date(2027, 1, 25) -> '25 Jan'."""
    return f"{d.day} {_MONTHS[d.month - 1]}"


def format_inr(amount: Decimal) -> str:
    """Indian grouping: 100000 -> '₹1,00,000'. Paise shown only if non-zero."""
    amount = Decimal(amount)
    sign = "-" if amount < 0 else ""
    amount = abs(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, paise = divmod(amount, 1)
    digits = str(int(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    text = f"₹{digits}"
    if paise:
        text += f".{int(paise * 100):02d}"
    return sign + text


def _rate(r: Decimal) -> str:
    """36.00 -> '36', 13.50 -> '13.5'."""
    text = format(Decimal(r), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _pct(balance: Decimal, limit: Decimal) -> Optional[Decimal]:
    if limit <= 0:
        return None
    return (balance / limit * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _overall(balances: dict[str, Decimal], cards: list[Card]) -> Optional[Decimal]:
    rated = [c for c in cards if c.limit > 0]
    total_limit = sum((c.limit for c in rated), ZERO)
    if total_limit <= 0:
        return None
    return _pct(sum((balances[c.name] for c in rated), ZERO), total_limit)


def _add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    year, month = d.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _next_statement(statement: date, today: date) -> date:
    months = 0
    while _add_months(statement, months) < today:
        months += 1
    return _add_months(statement, months)


def _util_do_by(card: Card, today: date) -> date:
    target = _next_statement(card.statement_date, today) - timedelta(days=STATEMENT_BUFFER_DAYS)
    return max(target, today)


def _overdue_key(acct) -> tuple:
    """Oldest overdue_since first; accounts without it follow, by due_date."""
    return (acct.overdue_since is None, acct.overdue_since or acct.due_date)


def _validate(inp: PlanInput) -> None:
    if inp.cash_available < 0:
        raise ValueError("cash_available cannot be negative")
    if inp.applications_last_6_months < 0:
        raise ValueError("applications_last_6_months cannot be negative")
    for c in inp.cards:
        for f in ("limit", "balance", "minimum_due", "overdue_amount", "interest_rate"):
            if getattr(c, f) < 0:
                raise ValueError(f"{c.name}: {f} cannot be negative")
    for ln in inp.loans:
        for f in ("emi", "overdue_amount", "interest_rate"):
            if getattr(ln, f) < 0:
                raise ValueError(f"{ln.name}: {f} cannot be negative")
    for acct in [*inp.cards, *inp.loans]:
        if acct.overdue_since is not None and acct.overdue_since > inp.today:
            raise ValueError(f"{acct.name}: overdue_since cannot be later than today")
    names = [c.name for c in inp.cards] + [ln.name for ln in inp.loans]
    if len(names) != len(set(names)):
        raise ValueError("account names must be unique")


# ------------------------------------------------------------------ diagnosis

def _diagnose(inp: PlanInput, shortfall: Decimal) -> list[DiagnosisItem]:
    items: list[tuple[str, int, DiagnosisItem]] = []  # (severity, category, item)

    def add(category: int, item: DiagnosisItem) -> None:
        items.append((item.severity, category, item))

    overdue = sorted((a for a in [*inp.cards, *inp.loans] if a.overdue_amount > 0),
                     key=_overdue_key)
    for name, amt in ((a.name, a.overdue_amount) for a in overdue):
        add(0, DiagnosisItem(
            "overdue", f"{format_inr(amt)} overdue on {name}",
            "Missed payments are reported to credit bureaus and are widely seen as the "
            "most damaging item on a report. Every extra month overdue makes it worse.",
            HIGH))

    if shortfall > 0:
        add(1, DiagnosisItem(
            "shortfall", f"{format_inr(shortfall)} short of this month's dues",
            "Your cash does not cover overdue amounts, EMIs and minimum dues. "
            "Anything left unpaid becomes a new missed payment.",
            HIGH))

    rated = sorted((c for c in inp.cards if c.limit > 0 and c.balance > TARGET * c.limit),
                   key=lambda c: (-(c.balance / c.limit), -c.interest_rate))
    for c in rated:
        pct = _pct(c.balance, c.limit)
        add(2, DiagnosisItem(
            "high_utilisation", f"{c.name} is {_rate(pct)}% used",
            f"{format_inr(c.balance)} of a {format_inr(c.limit)} limit. Lenders read high "
            "usage as credit stress; keeping each card under 30% is a common guideline.",
            HIGH if c.balance > c.limit / 2 else MEDIUM))

    balances = {c.name: c.balance for c in inp.cards}
    overall = _overall(balances, inp.cards)
    # Severity uses the rounded percentage the user sees: above 50% High, above 30% Medium.
    if overall is not None and overall > TARGET * 100:
        high = overall > HALF * 100
        add(3, DiagnosisItem(
            "overall_utilisation", f"Overall card usage is {_rate(overall)}%",
            "Across all your cards you are using more than half of your total limit. Lenders "
            "read this as heavy reliance on credit." if high else
            "Across all your cards you are using more than 30% of your total limit.",
            HIGH if high else MEDIUM))

    if inp.applications_last_6_months >= MANY_APPLICATIONS:
        add(4, DiagnosisItem(
            "many_applications",
            f"{inp.applications_last_6_months} credit applications in 6 months",
            "Each application usually triggers a hard enquiry. Many in a short time can "
            "look like credit hunger to lenders.",
            MEDIUM))

    for issue in inp.report_issues:
        add(5, DiagnosisItem(
            "report_issue", f"Possible report error: {issue}",
            "Errors on your report can drag it down for no fault of yours. "
            "Bureaus must investigate disputes.",
            MEDIUM))

    for c in inp.cards:
        if c.limit <= 0 and c.balance > 0:
            add(6, DiagnosisItem(
                "zero_limit", f"{c.name} has a balance but no limit entered",
                "We cannot work out its utilisation. Check the limit on your statement.",
                LOW))

    items.sort(key=lambda t: (_SEVERITY_ORDER[t[0]], t[1]))  # stable within category
    return [t[2] for t in items]


# --------------------------------------------------------------------- engine

def build_plan(inp: PlanInput) -> Plan:
    _validate(inp)
    today = inp.today
    cash = inp.cash_available
    cards = {c.name: c for c in inp.cards}
    balances = {c.name: c.balance for c in inp.cards}
    order = {name: i for i, name in enumerate([*cards, *(ln.name for ln in inp.loans)])}
    overall_before = _overall(balances, inp.cards)

    drafts: list[dict] = []  # actions before ranking
    remaining = cash

    def pay_card_or_loan(name: str, wanted: Decimal) -> tuple[Decimal, Decimal]:
        """Returns (amount paid, amount required). Card payments are capped at balance."""
        nonlocal remaining
        required = min(wanted, balances[name]) if name in cards else wanted
        paid = min(required, remaining)
        remaining -= paid
        if name in cards:
            balances[name] -= paid
        return paid, required

    def card_util(name: str) -> Optional[Decimal]:
        return _pct(balances[name], cards[name].limit) if name in cards else None

    required_total = ZERO
    unpaid: list[UnpaidItem] = []

    # Step 1: overdue amounts, oldest first (overdue_since, else due_date after dated ones).
    overdue = sorted((a for a in [*inp.cards, *inp.loans] if a.overdue_amount > 0),
                     key=lambda a: (*_overdue_key(a), -a.interest_rate, order[a.name]))
    for acct in overdue:
        before = card_util(acct.name)
        paid, required = pay_card_or_loan(acct.name, acct.overdue_amount)
        required_total += required
        kind_of = "card" if acct.name in cards else "loan"
        if paid < required:
            unpaid.append(UnpaidItem(acct.name, kind_of, "overdue", required, paid,
                                     required - paid, today))
        if paid > 0:
            if paid < required:
                title = f"Clear {format_inr(paid)} of the {format_inr(required)} overdue on {acct.name}"
                reason = (f"{format_inr(required - paid)} is still overdue, so this may still be "
                          "reported as a missed payment. Call the lender today.")
            else:
                title = f"Clear {format_inr(paid)} overdue on {acct.name}"
                reason = ("This is already late. Paying it today helps avoid a longer delay being "
                          "reported; payment history matters most.")
            drafts.append(dict(
                type="pay_overdue", account=acct.name, amount=paid, do_by_date=today,
                title=title, reason=reason, impact=HIGH, account_type=kind_of, amount_due=required,
                utilisation_before=before, utilisation_after=card_util(acct.name)))

    # Step 2: current EMIs and minimum dues, earliest due date first.
    dues = [(c, c.minimum_due) for c in inp.cards if c.minimum_due > 0]
    dues += [(ln, ln.emi) for ln in inp.loans if ln.emi > 0]
    dues.sort(key=lambda t: (t[0].due_date, -t[0].interest_rate, order[t[0].name]))
    for acct, amount in dues:
        before = card_util(acct.name)
        paid, required = pay_card_or_loan(acct.name, amount)
        required_total += required
        label = "minimum due" if acct.name in cards else "EMI"
        kind_of = "card" if acct.name in cards else "loan"
        do_by = max(acct.due_date, today)
        if paid < required:
            unpaid.append(UnpaidItem(acct.name, kind_of, label, required, paid, required - paid, do_by))
        if paid > 0:
            if paid < required:
                when = "today" if do_by == today else f"before {format_day(do_by)}"
                title = f"Pay {format_inr(paid)} of the {format_inr(required)} {label} on {acct.name}"
                reason = (f"{format_inr(required - paid)} is still unpaid, so this may still be "
                          f"reported as missed. Call the lender {when}.")
            else:
                title = f"Pay {format_inr(paid)} {label} on {acct.name}"
                reason = f"Paying the {label} on time keeps this account from being reported late."
            drafts.append(dict(
                type="pay_due", account=acct.name, amount=paid, do_by_date=do_by,
                title=title, reason=reason, impact=HIGH, account_type=kind_of, amount_due=required,
                utilisation_before=before, utilisation_after=card_util(acct.name)))

    shortfall = max(required_total - (cash - remaining), ZERO)

    # Step 3: utilisation, highest first, down to the next threshold.
    def worst_card() -> Optional[Card]:
        over = [c for c in inp.cards if c.limit > 0 and balances[c.name] > TARGET * c.limit]
        if not over:
            return None
        return min(over, key=lambda c: (-(balances[c.name] / c.limit), -c.interest_rate,
                                        order[c.name]))

    util_paid: dict[str, Decimal] = {}
    util_before: dict[str, Optional[Decimal]] = {}
    first_util_card: Optional[str] = None
    highest_rate_card = max(
        (c for c in inp.cards if balances[c.name] > 0),
        key=lambda c: (c.interest_rate, -order[c.name]), default=None)

    while remaining > 0:
        c = worst_card()
        if c is None:
            break
        ratio = balances[c.name] / c.limit
        threshold = max(t for t in THRESHOLDS if t < ratio)
        needed = (balances[c.name] - threshold * c.limit).quantize(
            Decimal("1"), rounding=ROUND_CEILING)
        pay = min(needed, remaining, balances[c.name])
        if pay <= 0:
            break
        if c.name not in util_paid:
            util_paid[c.name] = ZERO
            util_before[c.name] = card_util(c.name)
            first_util_card = first_util_card or c.name
        util_paid[c.name] += pay
        balances[c.name] -= pay
        remaining -= pay

    for name, amount in util_paid.items():
        before, after = util_before[name], card_util(name)
        drafts.append(dict(
            type="reduce_utilisation", account=name, amount=amount,
            do_by_date=_util_do_by(cards[name], today),
            title=f"Pay {format_inr(amount)} extra on {name}",
            reason=f"Brings {name} from {_rate(before)}% to {_rate(after)}% used. Pay before the "
                   "statement date so the lower balance is what gets reported.",
            impact=HIGH if before is not None and before > 50 else MEDIUM, account_type="card",
            utilisation_before=before, utilisation_after=after))

    notes: list[str] = []
    if first_util_card and highest_rate_card and highest_rate_card.name != first_util_card:
        hr = highest_rate_card
        notes.append(
            f"Trade-off: we put extra money on {first_util_card} because it is the most "
            f"heavily used card, and high usage is usually the bigger concern for lenders. {hr.name} "
            f"charges the highest interest ({_rate(hr.interest_rate)}% a year), so paying it first "
            "would save more interest but help utilisation less.")

    # Non-payment actions.
    if shortfall > 0:
        drafts.append(dict(
            type="contact_lender", account=None, amount=shortfall, do_by_date=today,
            title=f"Call your lender about the {format_inr(shortfall)} gap",
            reason="Still unpaid after this plan: " + "; ".join(
                f"{format_inr(u.unpaid)} {u.kind} on {u.account} "
                + ("(already late)" if u.kind == "overdue" else f"(due {format_day(u.due_date)})")
                for u in unpaid) + ". Call each lender before the due date to ask about a short "
                "extension or a payment plan, rather than silently missing the payment.",
            impact=HIGH))

    for issue in inp.report_issues:
        drafts.append(dict(
            type="raise_dispute", account=None, amount=None, do_by_date=today,
            title=f"Raise a dispute: {issue}",
            reason="File a free dispute with the credit bureau that shows this error, "
                   "attaching any proof you have. They must investigate and respond.",
            impact=MEDIUM))

    if inp.applications_last_6_months >= MANY_APPLICATIONS:
        drafts.append(dict(
            type="pause_applications", account=None, amount=None, do_by_date=today,
            title="Pause new loan and card applications",
            reason=f"You have made {inp.applications_last_6_months} applications in "
                   "6 months. Give it a few months before applying again.",
            impact=MEDIUM))

    if remaining > 0:
        target = max((c for c in inp.cards if balances[c.name] > 0),
                     key=lambda c: (c.interest_rate, -order[c.name]), default=None)
        if target:
            reason = (f"All dues are covered and every card is at or below 30%. Put this "
                      f"toward {target.name} (highest interest at {_rate(target.interest_rate)}%) "
                      "or keep it as a buffer for next month's dues.")
        else:
            reason = ("Nothing else needs paying right now. Keep it as a buffer so next "
                      "month's dues are covered on time.")
        drafts.append(dict(
            type="use_leftover", account=target.name if target else None, amount=remaining,
            account_type="card" if target else None,
            do_by_date=None, title=f"{format_inr(remaining)} left over",
            reason=reason, impact=LOW))

    actions = [Action(rank=i, **d) for i, d in enumerate(drafts, start=1)]
    return Plan(
        today=today, cash_available=cash, allocated=cash - remaining, unallocated=remaining,
        shortfall=shortfall, overall_utilisation_before=overall_before,
        overall_utilisation_after=_overall(balances, inp.cards),
        actions=actions, diagnosis=_diagnose(inp, shortfall), notes=notes, unpaid=unpaid)
