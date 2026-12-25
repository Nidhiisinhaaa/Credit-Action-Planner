"""Sample borrower profiles (dummy data). Dates are built relative to `today`
so the demo never shows an expired due date, whatever day it runs."""
from datetime import date, timedelta


def _d(today: date, days: int) -> str:
    return (today + timedelta(days=days)).isoformat()


def build_profiles(today: date) -> list[dict]:
    return [
        {
            "id": "maxed_out",
            "name": "Maxed-out card",
            "description": "One card almost at its limit, two others in reasonable shape.",
            "note": "Minimum dues already paid this month.",
            "input": {
                "cash_available": "20000",
                "cards": [
                    {"name": "Card A", "limit": "50000", "balance": "45000",
                     "minimum_due": "0", "overdue_amount": "0", "interest_rate": "36",
                     "statement_date": _d(today, 13), "due_date": _d(today, 33)},
                    {"name": "Card B", "limit": "100000", "balance": "40000",
                     "minimum_due": "0", "overdue_amount": "0", "interest_rate": "42",
                     "statement_date": _d(today, 17), "due_date": _d(today, 37)},
                    {"name": "Card C", "limit": "100000", "balance": "20000",
                     "minimum_due": "0", "overdue_amount": "0", "interest_rate": "30",
                     "statement_date": _d(today, 23), "due_date": _d(today, 43)},
                ],
                "loans": [],
                "applications_last_6_months": 1,
                "report_issues": [],
            },
        },
        {
            "id": "missed_emi",
            "name": "Missed EMI",
            "description": "Last month's two-wheeler EMI was missed. This month's EMI and "
                           "card dues are coming up too.",
            "note": "The missed EMI fell due 20 days ago.",
            "input": {
                "cash_available": "25000",
                "cards": [
                    {"name": "Rewards card", "limit": "80000", "balance": "52000",
                     "minimum_due": "2600", "overdue_amount": "0", "interest_rate": "36",
                     "statement_date": _d(today, 22), "due_date": _d(today, 12)},
                    {"name": "Fuel card", "limit": "30000", "balance": "9000",
                     "minimum_due": "450", "overdue_amount": "0", "interest_rate": "40",
                     "statement_date": _d(today, 25), "due_date": _d(today, 15)},
                ],
                "loans": [
                    {"name": "Two-wheeler loan", "emi": "4200", "overdue_amount": "4200",
                     "overdue_since": _d(today, -20), "interest_rate": "13",
                     "due_date": _d(today, 10)},
                ],
                "applications_last_6_months": 1,
                "report_issues": [],
            },
        },
        {
            "id": "too_many_applications",
            "name": "Too many applications",
            "description": "Five card and loan applications in six months, plus an "
                           "enquiry on the report that doesn't look familiar.",
            "note": "",
            "input": {
                "cash_available": "15000",
                "cards": [
                    {"name": "Card One", "limit": "30000", "balance": "12000",
                     "minimum_due": "600", "overdue_amount": "0", "interest_rate": "38",
                     "statement_date": _d(today, 9), "due_date": _d(today, 18)},
                    {"name": "New card", "limit": "50000", "balance": "8000",
                     "minimum_due": "400", "overdue_amount": "0", "interest_rate": "42",
                     "statement_date": _d(today, 14), "due_date": _d(today, 24)},
                ],
                "loans": [
                    {"name": "Personal loan", "emi": "6500", "overdue_amount": "0",
                     "interest_rate": "16", "due_date": _d(today, 5)},
                ],
                "applications_last_6_months": 5,
                "report_issues": ["Enquiry from a lender I never applied to"],
            },
        },
    ]
