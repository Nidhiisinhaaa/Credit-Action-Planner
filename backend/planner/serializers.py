"""Request validation (field-level errors) and plan -> JSON conversion."""
from dataclasses import fields as dc_fields
from datetime import date
from decimal import Decimal

from rest_framework import serializers

from .engine import Card, Loan, Plan, PlanInput

MAX_RUPEES = Decimal("100000000")  # ₹10 crore - a sanity cap for a demo


def money(label: str, required: bool = True, default=None) -> serializers.DecimalField:
    kwargs = {"required": required}
    if not required:
        kwargs["default"] = default
    return serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), max_value=MAX_RUPEES,
        error_messages={
            "required": f"Enter the {label}.",
            "invalid": f"Enter the {label} as a number of rupees, e.g. 25000.",
            "min_value": f"The {label} can't be negative.",
            "max_value": f"The {label} looks too large (over ₹10 crore).",
            "max_decimal_places": f"The {label} can have at most 2 decimal places (paise).",
            "max_digits": f"The {label} looks too large.",
            "null": f"Enter the {label}.",
        },
        **kwargs,
    )


def a_date(label: str, required: bool = True) -> serializers.DateField:
    return serializers.DateField(
        required=required, allow_null=not required, default=None if not required else serializers.empty,
        error_messages={
            "required": f"Enter the {label}.",
            "invalid": f"Enter the {label} as YYYY-MM-DD.",
            "null": f"Enter the {label}.",
        },
    )


def rate() -> serializers.DecimalField:
    return serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"),
        error_messages={
            "required": "Enter the interest rate (% a year).",
            "invalid": "Enter the interest rate as a number, e.g. 36.",
            "min_value": "The interest rate can't be negative.",
            "max_value": "The interest rate should be 100%% a year or less.",  # %% : validator uses %-format
        },
    )


def name_field() -> serializers.CharField:
    return serializers.CharField(
        max_length=40, trim_whitespace=True,
        error_messages={
            "required": "Give this account a name, e.g. 'HDFC card'.",
            "blank": "Give this account a name, e.g. 'HDFC card'.",
            "max_length": "Keep the name under 40 characters.",
        },
    )


class _AccountSerializer(serializers.Serializer):
    def validate_overdue_since(self, value):
        today = self.context.get("today")
        if value is not None and today is not None and value > today:
            raise serializers.ValidationError("Overdue since can't be a future date.")
        return value


class CardSerializer(_AccountSerializer):
    name = name_field()
    limit = money("credit limit")
    balance = money("balance")
    minimum_due = money("minimum due", required=False, default=Decimal("0"))
    overdue_amount = money("overdue amount", required=False, default=Decimal("0"))
    due_date = a_date("due date")
    statement_date = a_date("statement date")
    interest_rate = rate()
    overdue_since = a_date("overdue since date", required=False)


class LoanSerializer(_AccountSerializer):
    name = name_field()
    emi = money("EMI", required=False, default=Decimal("0"))
    overdue_amount = money("overdue amount", required=False, default=Decimal("0"))
    due_date = a_date("due date")
    interest_rate = rate()
    overdue_since = a_date("overdue since date", required=False)


class PlanInputSerializer(serializers.Serializer):
    today = serializers.DateField(required=False, error_messages={
        "invalid": "Enter today as YYYY-MM-DD."})
    cash_available = money("cash available this month")
    cards = CardSerializer(many=True, required=False, default=list, max_length=10,
                           error_messages={"max_length": "Add at most 10 cards."})
    loans = LoanSerializer(many=True, required=False, default=list, max_length=10,
                           error_messages={"max_length": "Add at most 10 loans."})
    applications_last_6_months = serializers.IntegerField(
        required=False, default=0, min_value=0, max_value=50,
        error_messages={
            "invalid": "Enter the number of applications as a whole number.",
            "min_value": "The number of applications can't be negative.",
            "max_value": "That's more applications than we can plan for (max 50).",
        })
    report_issues = serializers.ListField(
        child=serializers.CharField(max_length=200, error_messages={
            "blank": "Describe the issue or remove it.",
            "max_length": "Keep each issue under 200 characters."}),
        required=False, default=list, max_length=10,
        error_messages={"not_a_list": "Report issues must be a list of short descriptions.",
                        "max_length": "Add at most 10 report issues."})

    def validate(self, attrs):
        # Account names identify actions in the plan, so they must be unique.
        seen: set[str] = set()
        errors: dict[str, list[dict]] = {}
        for group in ("cards", "loans"):
            group_errors = []
            for acct in attrs.get(group, []):
                key = acct["name"].casefold()
                if key in seen:
                    group_errors.append({"name": ["Each card and loan needs a different name."]})
                else:
                    group_errors.append({})
                seen.add(key)
            if any(group_errors):
                errors[group] = group_errors
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


def to_plan_input(data: dict, today: date) -> PlanInput:
    return PlanInput(
        today=today,
        cash_available=data["cash_available"],
        cards=[Card(**c) for c in data["cards"]],
        loans=[Loan(**ln) for ln in data["loans"]],
        applications_last_6_months=data["applications_last_6_months"],
        report_issues=list(data["report_issues"]),
    )


IMPACT_NOTE = ("Impact labels (High, Medium, Low) are our own estimates. Credit bureaus "
               "do not publish their formulas, so we never predict a score or points.")


def _jsonable(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if hasattr(value, "__dataclass_fields__"):
        return {f.name: _jsonable(getattr(value, f.name)) for f in dc_fields(value)}
    return value


def _rupees(value):
    return None if value is None else str(Decimal(value).quantize(Decimal("0.01")))


def plan_to_dict(plan: Plan) -> dict:
    """Money as strings with 2 decimals (no float rounding); utilisation as '42.0'."""
    out = _jsonable(plan)
    for key in ("cash_available", "allocated", "unallocated", "shortfall"):
        out[key] = _rupees(getattr(plan, key))
    for action, src in zip(out["actions"], plan.actions):
        action["amount"] = _rupees(src.amount)
        action["amount_due"] = _rupees(src.amount_due)
    for item, src in zip(out["unpaid"], plan.unpaid):
        for key in ("amount_due", "paid", "unpaid"):
            item[key] = _rupees(getattr(src, key))
    out["impact_note"] = IMPACT_NOTE
    return out


# ---------------------------------------------------------------- "Explain simply"

ACTION_TYPES = ("pay_overdue", "pay_due", "reduce_utilisation", "contact_lender",
                "raise_dispute", "pause_applications", "use_leftover")


class PlanActionSerializer(serializers.Serializer):
    rank = serializers.IntegerField(min_value=1, max_value=100)
    type = serializers.ChoiceField(choices=ACTION_TYPES)
    title = serializers.CharField(max_length=300)
    amount = serializers.CharField(max_length=20, allow_null=True, required=False)
    do_by_date = serializers.CharField(max_length=10, allow_null=True, required=False)
    reason = serializers.CharField(max_length=600, allow_blank=True, required=False, default="")
    impact = serializers.ChoiceField(choices=("High", "Medium", "Low"))
    account = serializers.CharField(max_length=40, allow_null=True, required=False)
    utilisation_before = serializers.CharField(max_length=10, allow_null=True, required=False)
    utilisation_after = serializers.CharField(max_length=10, allow_null=True, required=False)
    account_type = serializers.ChoiceField(choices=("card", "loan"), allow_null=True, required=False)
    amount_due = serializers.CharField(max_length=20, allow_null=True, required=False)


class FinishedPlanSerializer(serializers.Serializer):
    actions = PlanActionSerializer(many=True, max_length=40)
    shortfall = serializers.CharField(max_length=20, required=False, default="0")
    unallocated = serializers.CharField(max_length=20, required=False, default="0")
    notes = serializers.ListField(child=serializers.CharField(max_length=600), required=False,
                                  default=list, max_length=10)


class ExplainRequestSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=("en", "hi"), error_messages={
        "invalid_choice": "Language must be 'en' (English) or 'hi' (Hindi)."})
    plan = FinishedPlanSerializer()
