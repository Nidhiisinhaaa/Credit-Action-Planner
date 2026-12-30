<div align="center">

<img src="frontend/public/favicon.svg" alt="" width="72" height="72">

# Credit Action Planner

**"I have ₹X this month. What exactly should I do with it to help my credit score most?"**

A ranked, dated action plan in rupees for Indian borrowers: what to pay, how much, to which
account, and by when, with the reason for every step.

[![Tests](https://github.com/Nidhiisinhaaa/Credit-Action-Planner/actions/workflows/tests.yml/badge.svg)](https://github.com/Nidhiisinhaaa/Credit-Action-Planner/actions/workflows/tests.yml)
![Django](https://img.shields.io/badge/Django-5.2-0e6b57?logo=django&logoColor=white)
![React](https://img.shields.io/badge/React-19-0e6b57?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.8-0e6b57?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind-4-0e6b57?logo=tailwindcss&logoColor=white)

[What it does](#what-it-does) · [Setup](#setup) · [API](#api) · [Roadmap](#roadmap-deliberately-out-of-scope) · [5-minute demo](#5-minute-demo-script)

<img src="docs/plan-screenshot.png" alt="The plan screen for the Missed EMI sample: ₹25,000 planned, card usage from 55.5% to 40.4%, step 1 clears the ₹4,200 overdue today, step 2 pays the ₹4,200 EMI by 5 January" width="640">

</div>

| 🧭 Clear order | 📅 Real dates | 🔁 What-if, live | 🗣️ English + हिन्दी |
|---|---|---|---|
| Overdue first, then dues, then card usage down to 75 / 50 / 30% | Every step has a "do by" date, before the statement date where it matters | Change the cash or try "miss an EMI" and see the plan change | "Explain simply" rewords the plan; AI or template, always labelled |

> **Honest by design:** no score predictions, no PAN, Aadhaar or bank logins, nothing stored on a
> server. No login, dummy data only. *Educational tool, not financial advice.*

## What it does

1. **Details**: cards (limit, balance, minimum due, overdue, dates, interest) and loans (EMI,
   overdue, due date), recent credit applications and anything wrong on your report.
   Or pick one of three sample borrowers.
2. **Diagnosis**: what is hurting your credit, ordered by severity, with the reason.
3. **Plan**: steps in priority order, each with an amount, a "do by" date, a reason,
   an impact label and the card usage before and after.
4. **What-if**: move a cash slider, or switch on "Miss an EMI" / "Apply for a new card".
   The plan is recalculated live by the server. Warnings are in words, never points.
5. **Explain simply**: plain-language wording of the plan in **English or Hindi**.
6. **Tracker**: "Use this plan" saves it in your browser. Tick steps off as you pay them.

### How the plan is decided (`backend/planner/engine.py`)

The engine is pure Python with no framework imports. It never reads the clock (today is an
input), it always gives the same answer for the same input, and money is `Decimal`.

1. **Overdue amounts first**, oldest first. Late payments do the most damage.
2. **EMIs and minimum dues**, earliest due date first, so nothing new goes late.
3. **Card usage**: the most-used card is brought down to the next threshold (75% → 50% → 30%),
   then the next card, until every card is at or below 30% or the cash runs out. These payments
   are due 2 days before the card's next statement date, which is when the balance gets reported.
4. **Leftover** cash is returned as unallocated, with a suggestion.

If steps 1 and 2 can't be covered, the plan shows the shortfall and a "contact your lender" step.
It also adds steps for 3+ recent applications (pause applying) and for report errors (raise a
dispute). When the most-used card is not the one with the highest interest, a note explains the trade-off.

### Honesty rules

- We **never predict a score or point gain**. Bureau formulas are not public.
- Impact labels (High / Medium / Low) are our own estimates, and the UI says so.
- We never ask for PAN, Aadhaar, card numbers or bank logins. Nothing is stored on the server.

### AI explanations (`backend/planner/explain.py`)

- The model gets **only the finished plan**: steps, totals and notes. It never sees the raw input.
- It writes **words only**: one short text per step plus a summary. The app shows the amounts and
  dates itself, straight from the plan, so the AI cannot change amounts, order or dates.
- Every answer is checked: one text per step, same ranks in the same order, and **no amounts or
  dates**: no digits (Devanagari too), no ₹, no money words ("rupees", "thousand", "हज़ार").
  If any check fails, the app uses template text.
- **Template text instead** when the key is missing or wrong, on a rate limit, with no internet, or
  when the reply takes longer than **5 seconds**. The demo never breaks.
- The UI shows an **"AI text"** or **"Template text"** badge, plus the provider name for AI text.
- The API is called **only when you click "Explain simply"** (or switch language), never when
  the what-if slider moves. Replies are cached for the same plan and language, in the browser and
  on the server, so you don't spend your free quota twice.
- **Rate limits** on `POST /api/explain`: 5 a minute per IP and 80 a day for the whole app (below
  Groq's free daily limit). Only requests that would really call the AI count: cached replies and
  template text don't. Over a limit, you get template text marked "too many AI requests right now".
- Two providers, chosen with `CAP_LLM_PROVIDER`:

  | Provider | Key variable | Default model (`CAP_LLM_MODEL` overrides) |
  |---|---|---|
  | `groq` | `GROQ_API_KEY` | `openai/gpt-oss-120b`, strict JSON schema, low reasoning effort |
  | `anthropic` | `ANTHROPIC_API_KEY` | `claude-opus-5-6`, JSON schema, refusal fallback |

  If `CAP_LLM_PROVIDER` is not set, Groq is used when `GROQ_API_KEY` is set, otherwise Anthropic.
  Groq is called over plain HTTPS, with no extra package. Groq's free plan has low limits (about
  10 requests a minute and 100 a day for this model), and the cache helps with those.
  Opus 5.6 needs an Anthropic org with 30-day data retention; otherwise use `claude-opus-5-5`.

## Setup

Needs **Python 3.10+** and **Node 20+** (developed on Python 3.10 and Node 24).

```bash
# Backend (terminal 1)
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
.venv/Scripts/python manage.py runserver                    # http://127.0.0.1:8000

# Frontend (terminal 2)
cd frontend
npm install
npm run dev                                                 # http://localhost:5173
```

Open http://localhost:5173. The Vite dev server proxies `/api` to Django on port 8000.

### Optional: AI explanations

The app works fully without this, using template text. To turn on AI wording, put your settings in
**`backend/.env`**. Django loads it automatically every time it starts (`manage.py`, `wsgi.py`).

```powershell
cd backend
copy .env.example .env        # macOS/Linux: cp .env.example .env
```

Open `backend/.env` in your editor and fill in your key (free Groq key: https://console.groq.com/keys):

```
CAP_LLM_PROVIDER=groq
GROQ_API_KEY=<your Groq key>
```

Then run `.venv\Scripts\python manage.py runserver` as usual. Restart Django after editing `.env`.

- `backend/.env` is git-ignored. Never commit it, and never paste the key into chats or issues.
- A variable set in the terminal (`$env:GROQ_API_KEY = "..."`) wins over `.env`.
- For Claude, use `CAP_LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`. `CAP_LLM_MODEL` changes the model.
- Tests never read `.env`: pytest loads Django settings, not `manage.py`, and the explain tests also
  clear every key and block all network calls.

### Tests

```bash
cd backend  && .venv/Scripts/python -m pytest -q     # engine, API, explain (never calls the real LLM)
cd frontend && npm run typecheck && npm test && npm run build
```

CI (`.github/workflows/tests.yml`) runs both on every pull request into `main`. It uses no secrets,
and the API keys are empty. Explanation tests use mocks only: a guard fails any test that tries
to reach Groq or Anthropic.

## API

| Method | Path | What |
|---|---|---|
| GET | `/api/profiles` | 3 sample borrowers, dates relative to today |
| POST | `/api/plan` | input → plan (actions, diagnosis, notes). Optional `today` (else IST date) |
| POST | `/api/explain` | `{plan, language: "en" \| "hi"}` → `{source: "ai" \| "template", provider?, model?, reason?, summary, steps}` |
| GET | `/healthz` | `{"status": "ok"}` for Render's health check (no database, no AI) |

Validation errors are field-level, for example `{"cards": [{}, {"balance": ["..."]}]}`.
Money is sent as strings such as `"20000.00"`.

## Project layout

```
backend/   Django 5.2 + DRF. planner/engine.py (rules), profiles.py, serializers.py, views.py, explain.py
           config/env.py loads backend/.env; .env.example is the template
frontend/  React 19 + Vite + TypeScript + Tailwind 4. src/screens/*, api.ts, whatif.ts, tracking.ts
docs/      README screenshot
build.sh   Render build: pip install, npm ci, npm run build
render.yaml  Render Blueprint (one free web service)
```

## Deploy on Render (free, one web service)

One Render web service runs everything. Django serves the API (`/api/...`, `/healthz`) **and** the
built React app (`/`) through [WhiteNoise](https://whitenoise.readthedocs.io/). There is no separate
frontend host and no CORS. The frontend calls the relative path `/api`, so it works the same
locally (Vite proxies `/api` to Django) and on Render.

**What's in the repo**
- `render.yaml`: a Blueprint for one `free` Python web service, region Singapore (closest to India).
- `build.sh`: `pip install`, then `npm ci && npm run build`. Node and npm are preinstalled in every
  Render runtime. There is no `collectstatic` and no `migrate`.
- Start: `gunicorn config.wsgi:application --workers 1 --threads 4`. One process keeps the in-memory
  rate limits and AI cache consistent, and the threads stop one slow AI call from blocking everyone.
- `GET /healthz` is the health check.

**Settings come from the environment** (`backend/config/settings.py`)

| Variable | On Render | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | generated by Render | dev key on laptops; **startup fails on Render without it** |
| `DJANGO_DEBUG` | `0` | off (`.env.example` turns it on for local work) |
| `DJANGO_ALLOWED_HOSTS` | optional, for a custom domain | `localhost,127.0.0.1,testserver` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | optional, for a custom domain | none |
| `DJANGO_NUM_PROXIES` | `1` (client IP for rate limits) | `0` |
| `CAP_EXPLAIN_PER_MINUTE` / `CAP_EXPLAIN_PER_DAY` | `5` / `80` | `5` / `80` |
| `GROQ_API_KEY` | **secret**, `sync: false`: you type it in the dashboard | none (template text) |

The `onrender.com` hostname (`RENDER_EXTERNAL_HOSTNAME`, set by Render) is added to `ALLOWED_HOSTS`
and `CSRF_TRUSTED_ORIGINS` automatically. On Render, HTTPS is enforced: HTTP redirects to HTTPS
(except `/healthz`), with secure cookies and a one-day HSTS.

**Nothing is stored on the server.** The app has no database (`DATABASES = {}`): Render's free disk
is wiped on every restart, so nothing may depend on SQLite. Saved plans live in the browser's
localStorage. Rate-limit counters and cached AI replies are in memory and reset on restart.
The daily limit is therefore best-effort; if Groq's own limit is hit, the app still shows template text.

**Steps (done by you, in your Render account)**
1. Render dashboard → **New → Blueprint** → connect this GitHub repo. Render reads `render.yaml`.
2. When asked for `GROQ_API_KEY`, paste your Groq key **there** (never in a file or chat).
   Leave it empty to run with template text only.
3. Create. The first build takes a few minutes. Open `https://<service-name>.onrender.com`.
4. After that, every merge to `main` redeploys automatically (`autoDeployTrigger: commit`).

**Free plan notes:** the service sleeps after 15 minutes without traffic, and waking it takes
about a minute. Render shows its own loading page for the first page load; if the app is already
open, it shows **"Waking up the server…"** while a request is slow. **Before a demo, open the app
a minute early.** Free instance hours (750 a month) are plenty for one service.

## Roadmap (deliberately out of scope)

- Live CIBIL / bureau integration (needs consent flows and a licensed partner)
- Bank account linking (Account Aggregator) to read balances and dues automatically
- Making payments from inside the app
- A chatbot (the plan stays deterministic; AI only rewords it)
- A native mobile app (the web app is mobile-first)

---

## 5-minute demo script

**0:00 Problem (30s).** "Most credit apps show you a score. They don't tell you what to do with
the ₹20,000 you actually have this month. This app answers exactly that: a ranked, dated plan in rupees."

**0:30 Sample: Missed EMI (90s).** Click **Missed EMI**.
- *Diagnosis*: the overdue EMI is at the top as High severity. Point out that the server sends
  this list in order, and the frontend never calculates it.
- *Plan*: step 1 clears the ₹4,200 overdue **today**. Step 2 is this month's EMI. Steps 3–4 are the card
  minimum dues by their due dates. Then extra goes to the Rewards card, due 2 days before its
  statement date, "because that's when the balance gets reported."
- Read the usage bar: Rewards card before and after. "No score prediction. Impact is our own estimate."

**2:00 What-if (60s).**
- Drag cash down to ₹10,000: a **shortfall** appears with a "contact your lender" step.
- Switch on **Miss an EMI**: a high-risk warning appears and **saving is blocked**.
- Switch it off and turn on **Apply for a new card**: the trade-offs are explained in words, with no points.

**3:00 Explain simply (45s).** Click **Explain simply**, then **हिन्दी**.
- "The AI only sees the finished plan and writes words. The amounts and dates you see come from
  the engine, and the server rejects any AI text containing a number. No key or an error means template
  text, which is why it works offline right now."

**3:45 Track it (30s).** Reset the slider, click **Use this plan**, open **Tracker**, tick step 1.
Reload: the ticks stay (localStorage, nothing on a server).

**4:15 Engineering (45s).** The engine is pure Python with `today` as an input, so it is deterministic
and easy to test. Show the test counts (pytest + vitest) and CI on PRs. One PR per phase. Roadmap:
bureau integration, Account Aggregator, payments.
