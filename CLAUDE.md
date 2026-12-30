# Credit Action Planner (interview demo 7 Jan 2027)
"I have ₹X this month. What should I do with it?" -> ranked, dated ₹ plan. Indian users, no login, dummy data.

## Stack
- backend/: Django 5.2 + DRF 3.16, SQLite (no models), pytest + pytest-django
- frontend/: React 19 + Vite 6 + TS + Tailwind 4 + Vitest. No router: App.tsx switches screens.
  api.ts, form.ts (light checks; server is truth), format.ts, ui.tsx, whatif.ts (cash; miss EMI =
  earliest-due EMI 0; new card = +1 application), tracking.ts (localStorage saved-plan.v1).

## Commands
- backend/: setup `python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt`;
  tests `.venv/Scripts/python -m pytest -q`; server `.venv/Scripts/python manage.py runserver` (:8000)
- frontend/: `npm install`; `npm run dev` (:5173, proxies /api to :8000); `npm test`; `npm run build`
- backend/.env (git-ignored; template .env.example) is loaded by manage.py/wsgi.py via config/env.py,
  never by settings.py, so pytest never sees it. Shell variables win. Never open/print the real .env.
- Deploy: ONE Render free service (render.yaml, build.sh); Django serves frontend/dist (WhiteNoise); no DB.

## API (planner/views.py, serializers.py, profiles.py)
- GET /api/profiles: 3 sample profiles {id,name,description,note,input}; dates relative to server today.
- POST /api/plan: profile-shaped input (+ optional `today`, else IST date) -> plan JSON (actions,
  diagnosis, notes, impact_note). Money "20000.00", util "42.0". 400s are DRF field-level; names unique.

## Engine rules (planner/engine.py)
- No framework imports, no system clock. `today` is an input. Deterministic. Money is Decimal.
- Order: 1) overdue, oldest `overdue_since` first, accounts without it after, by due_date;
  2) EMIs + minimum dues, earliest due date first; 3) utilisation: highest-util card down to next
  threshold (75/50/30%), repeat until all <=30% or cash runs out, ties by higher interest;
  4) leftover = unallocated + suggestion.
- Every card payment reduces its balance. Never pay > cash or > balance. Overdue is separate from
  minimum_due/EMI. `overdue_since` later than today -> ValueError (API: field error).
- Shortfall = sum of `unpaid` items; "contact lender" lists them. Partial step: "Pay ₹X of the ₹Y ...",
  rest may still be reported (never "prevents"). Util card != highest-interest card -> trade-off note. >=3 applications -> pause action. Each report issue -> dispute action.
- Zero limit/balance, no cards, no cash must not crash; zero-limit cards excluded from utilisation.
  Overdue do_by = today. EMI/min due do_by = due_date (or today if past).

## Product rules (added after plan review)
1. Dates: `today` is an engine input; never read the clock in engine.py. Utilisation payments are
   due by the card's next statement_date minus 2 days, or today if too close.
2. Diagnosis: engine returns it ordered; frontend never computes it. Overall usage (shown 1 dp): >50% High, >30% Medium.
3. Tracking: what-if slider must not wipe ticked actions. "Use this plan" saves a plan; only that
   saved plan is tracked (localStorage). Plans with "Miss an EMI" on can't be saved.

## Honesty rules
- Never predict a score or point gain. Impact labels are our own estimates. Say so in UI.
- Footer: "Educational tool, not financial advice". Never ask for PAN, Aadhaar, card numbers, logins.
- LLM (explain.py, POST /api/explain {plan, language en|hi}): CAP_LLM_PROVIDER groq (GROQ_API_KEY,
  openai/gpt-oss-120b) | anthropic; CAP_LLM_MODEL. Sees only the finished plan, writes words only;
  gets rank/type/impact/partial + labels "Card 1" only (names restored server-side); reject unless ranks match + no digits/₹/money words (labels exempt); key/429/offline/>5s -> template. Click-only, cached. Limits 5/min/IP + 80/day (real calls only).

## Workflow
- One branch + PR per phase into main (github.com/Nidhiisinhaaa/Credit-Action-Planner); user merges.
  Never commit/push to main. No gh CLI: PRs via GitHub API + git's credential. Commits/PRs under
  the user's name only: NO Claude co-author line, NO "Generated with" line.
- CI: .github/workflows/tests.yml on PRs into main (pytest; typecheck+test+build). No secrets,
  never call a real LLM in tests (mocks + guard; keys empty). No deploy steps.
- No deploys/deletions without asking. Few deps. Each phase: all tests, update this file, STOP till "next".

## Phases 1-5 + extras DONE (PRs #1-#10). Severity #11, partial/unpaid/privacy <- IN REVIEW. Design: paper bg,
teal accent #0e6b57, Fraunces + Inter, en-IN ₹. What-if: words only, no points. Tests: engine base cards A 45k/50k, B 40k/1L, C 20k/1L, TODAY 2027-01-05; overdue-EMI tests use emi=0.
