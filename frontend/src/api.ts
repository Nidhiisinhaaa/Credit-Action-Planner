// Types mirror backend/planner/serializers.py. Money and percentages arrive as strings.

export type Severity = 'High' | 'Medium' | 'Low'

export interface CardIn {
  name: string
  limit: string
  balance: string
  minimum_due: string
  overdue_amount: string
  due_date: string
  statement_date: string
  interest_rate: string
  overdue_since?: string | null
}

export interface LoanIn {
  name: string
  emi: string
  overdue_amount: string
  due_date: string
  interest_rate: string
  overdue_since?: string | null
}

export interface PlanRequest {
  today?: string
  cash_available: string
  cards: CardIn[]
  loans: LoanIn[]
  applications_last_6_months: number
  report_issues: string[]
}

export interface Profile {
  id: string
  name: string
  description: string
  note: string
  input: PlanRequest
}

export type ActionType =
  | 'pay_overdue'
  | 'pay_due'
  | 'reduce_utilisation'
  | 'contact_lender'
  | 'raise_dispute'
  | 'pause_applications'
  | 'use_leftover'

export interface Action {
  rank: number
  type: ActionType
  title: string
  amount: string | null
  do_by_date: string | null
  reason: string
  impact: Severity
  account: string | null
  utilisation_before: string | null
  utilisation_after: string | null
}

export interface DiagnosisItem {
  code: string
  issue: string
  reason: string
  severity: Severity
}

export interface Plan {
  today: string
  cash_available: string
  allocated: string
  unallocated: string
  shortfall: string
  overall_utilisation_before: string | null
  overall_utilisation_after: string | null
  actions: Action[]
  diagnosis: DiagnosisItem[]
  notes: string[]
  impact_note: string
}

/** Server validation errors, nested like the request: {"cards": [{}, {"balance": ["..."]}]} */
export type ServerErrors = { [key: string]: unknown }

export class NetworkError extends Error {}

const DOWN = "We couldn't reach the planner. Check that the backend is running, then try again."

function failure(res: Response): NetworkError {
  // In dev, Vite's proxy answers 500 when Django is down, so treat every 5xx the same way.
  return new NetworkError(res.status >= 500 ? DOWN : `Something went wrong (error ${res.status}). Please try again.`)
}

async function call(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(path, init)
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e // superseded request, not an outage
    throw new NetworkError(DOWN)
  }
}

export async function fetchProfiles(): Promise<Profile[]> {
  const res = await call('/api/profiles')
  if (!res.ok) throw failure(res)
  return res.json()
}

export type PlanResult = { ok: true; plan: Plan } | { ok: false; errors: ServerErrors }

export async function fetchPlan(body: PlanRequest, signal?: AbortSignal): Promise<PlanResult> {
  const res = await call('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (res.status === 400) return { ok: false, errors: await res.json() }
  if (!res.ok) throw failure(res)
  return { ok: true, plan: await res.json() }
}

// ---------------------------------------------------------------- "Explain simply"

export type Language = 'en' | 'hi'

export interface Explanation {
  language: Language
  source: 'ai' | 'template'
  provider?: 'groq' | 'anthropic'
  model?: string
  summary: string
  steps: { rank: number; text: string }[]
  note: string
}

/** Sends only the finished plan. The server never fails this: it falls back to template text. */
export async function fetchExplanation(plan: Plan, language: Language, signal?: AbortSignal): Promise<Explanation> {
  const res = await call('/api/explain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ language, plan }),
    signal,
  })
  if (!res.ok) throw failure(res)
  return res.json()
}
