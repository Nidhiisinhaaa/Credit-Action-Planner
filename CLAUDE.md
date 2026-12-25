# Credit Action Planner

"I have ₹X this month. What should I do with it to help my credit score most?"
Returns a ranked, dated action plan in rupees for Indian borrowers. Interview demo on 7 Jan 2027.
No login, dummy data only.

## Stack
- backend/: Django + DRF, SQLite, pytest. Engine is pure Python: `backend/planner/engine.py`
- frontend/: React + Vite + TypeScript + Tailwind, mobile-first (from Phase 3)

## Commands (from backend/)
- Setup: `python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt`
- Tests: `.venv/Scripts/python -m pytest -q`

## Engine rules (engine.py)
- No framework imports, no system clock. `today` is an input. Deterministic. Money is Decimal.
- Order: 1) overdue, oldest `overdue_since` first, accounts without it after, by due_date; 2) EMIs + minimum dues, earliest due date first;
  3) utilisation: highest-util card down to next threshold (75/50/30%), repeat until all <=30%
  or cash runs out, ties by higher interest; 4) leftover = unallocated + suggestion.
- Every card payment (overdue, min due, extra) reduces its balance. Never pay > cash or > balance.
- Steps 1+2 not covered -> `shortfall` + "contact lender before due date" action.
- Utilisation card != highest-interest card -> trade-off note in `plan.notes`.
- >=3 applications in 6 months -> pause action. Each report issue -> dispute action.
- Zero limit/balance, no cards, no cash must not crash. Zero-limit cards excluded from utilisation.
- Overdue do_by = today. EMI/min due do_by = due_date (or today if past).
- Overdue amounts are separate from minimum_due and the current EMI.
- `overdue_since` (optional, cards and loans) later than today -> ValueError.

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
- One branch per phase (phase-N-name), one PR per phase into main on
  github.com/Nidhiisinhaaa/Credit-Action-Planner. Never commit/push to main; user merges. No gh CLI: open PRs via API/web.
- No deploys or deletions without asking. Few dependencies, no extra abstractions.
- After each phase: run tests, update this file, report, STOP until user says "next".

## Phases
1. Engine and tests  <- DONE (branch phase-1-engine, 38 tests, PR open)
2. API and sample profiles  <- NEXT
3. Input, diagnosis and plan screens
4. What-if and tracking
5. AI explanations, README, 5-minute demo script

## Test fixture notes
- Base cards: A 45k/50k (36%), B 40k/1L (42%), C 20k/1L (30%). TODAY = 2027-01-05.
- "Overdue loan EMI" tests use a loan with overdue_amount=8000 and emi=0 (no current EMI).
