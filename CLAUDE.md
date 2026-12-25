# Credit Action Planner

"I have ₹X this month. What should I do with it to help my credit score most?"
Ranked, dated action plan in rupees for Indian borrowers. Interview demo 7 Jan 2027. No login, dummy data.

## Stack
- backend/: Django 5.2 + DRF 3.16, SQLite (no models), pytest + pytest-django
- frontend/: React + Vite + TypeScript + Tailwind, mobile-first (from Phase 3)

## Commands (from backend/)
- Setup: `python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt`
- Tests: `.venv/Scripts/python -m pytest -q`   Server: `.venv/Scripts/python manage.py runserver`

## API (planner/views.py, serializers.py, profiles.py)
- GET /api/profiles: 3 sample profiles {id,name,description,note,input}; dates relative to server today.
- POST /api/plan: profile-shaped input (+ optional `today`, else IST date) -> plan JSON with
  actions, diagnosis, notes, impact_note. Money as "20000.00" strings, utilisation as "42.0".
- 400 errors are DRF field-level: {"cards": [{}, {"balance": ["..."]}]}. Names unique (case-insensitive).

## Engine rules (planner/engine.py)
- No framework imports, no system clock. `today` is an input. Deterministic. Money is Decimal.
- Order: 1) overdue, oldest `overdue_since` first, accounts without it after, by due_date;
  2) EMIs + minimum dues, earliest due date first; 3) utilisation: highest-util card down to next
  threshold (75/50/30%), repeat until all <=30% or cash runs out, ties by higher interest;
  4) leftover = unallocated + suggestion.
- Every card payment reduces its balance. Never pay > cash or > balance. Overdue is separate from
  minimum_due/EMI. `overdue_since` later than today -> ValueError (API: field error).
- Steps 1+2 not covered -> `shortfall` + "contact lender" action. Util card != highest-interest
  card -> trade-off note. >=3 applications -> pause action. Each report issue -> dispute action.
- Zero limit/balance, no cards, no cash must not crash. Zero-limit cards excluded from utilisation.
- Overdue do_by = today. EMI/min due do_by = due_date (or today if past).

## Product rules (added after plan review)
1. Dates: `today` is passed into the engine; never read the clock in engine.py. Utilisation
   payments must be done by the card's next statement_date minus 2 days, or today if too close.
2. Diagnosis: the engine returns an ordered list (code, issue, reason, severity) and
   POST /api/plan includes it. The frontend never calculates diagnosis.
3. Tracking: the what-if slider must not wipe ticked actions. A "Use this plan" button saves a
   plan; only that saved plan is tracked (localStorage).

## Honesty rules
- Never predict a score or point gain. Impact labels are our own estimates. Say so in UI.
- Footer: "Educational tool, not financial advice". Never ask for PAN, Aadhaar, card numbers, logins.
- LLM explanations get only the finished plan, cannot change amounts/order/dates; template fallback.

## Workflow
- One branch + one PR per phase into main (github.com/Nidhiisinhaaa/Credit-Action-Planner).
  Never commit/push to main; user merges. No gh CLI: open PRs via GitHub API with git's credential.
- No deploys or deletions without asking. Few dependencies, no extra abstractions.
- After each phase: run tests, update this file, report, STOP until user says "next".

## Phases
1. Engine and tests  <- DONE (merged, PR #1)
2. API and sample profiles  <- DONE on phase-2-api (67 tests), PR open
3. Input, diagnosis and plan screens  <- NEXT
4. What-if and tracking
5. AI explanations, README, 5-minute demo script

Test notes: engine base cards A 45k/50k (36%), B 40k/1L (42%), C 20k/1L (30%), TODAY 2027-01-05;
"overdue loan EMI" tests use overdue_amount=8000, emi=0. API tests use today 2027-01-07.
