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
  account_type?: 'card' | 'loan' | null
  /** Overdue/EMI/minimum due steps: the full amount owed. Less than `amount` = partial payment. */
  amount_due?: string | null
}

/** An overdue amount, EMI or minimum due this month's cash does not fully cover. */
export interface UnpaidItem {
  account: string
  account_type: 'card' | 'loan'
  kind: 'overdue' | 'minimum due' | 'EMI'
  amount_due: string
  paid: string
  unpaid: string
  due_date: string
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
  /** Sums to `shortfall`. Missing in plans saved before this field existed. */
  unpaid?: UnpaidItem[]
}

/** Server validation errors, nested like the request: {"cards": [{}, {"balance": ["..."]}]} */
export type ServerErrors = { [key: string]: unknown }

export class NetworkError extends Error {}

const DOWN = "We couldn't reach the planner. Check that the backend is running, then try again."

function failure(res: Response): NetworkError {
  // In dev, Vite's proxy answers 500 when Django is down, so treat every 5xx the same way.
  return new NetworkError(res.status >= 500 ? DOWN : `Something went wrong (error ${res.status}). Please try again.`)
}

// ---------------------------------------------------------------- slow server ("waking up")
// Render's free plan puts the server to sleep after 15 idle minutes; the first request then
// takes up to a minute. Any request still pending after its threshold counts as "slow".

export const SLOW_AFTER_MS = 3000
let slowCount = 0
const slowListeners = new Set<() => void>()

export function isServerSlow(): boolean {
  return slowCount > 0
}

export function onServerSlowChange(listener: () => void): () => void {
  slowListeners.add(listener)
  return () => slowListeners.delete(listener)
}

function setSlow(delta: number) {
  slowCount += delta
  slowListeners.forEach((l) => l())
}

async function call(path: string, init?: RequestInit, slowAfterMs = SLOW_AFTER_MS): Promise<Response> {
  let slow = false
  const timer = setTimeout(() => {
    slow = true
    setSlow(+1)
  }, slowAfterMs)
  try {
    return await fetch(path, init)
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e // superseded request, not an outage
    throw new NetworkError(DOWN)
  } finally {
    clearTimeout(timer)
    if (slow) setSlow(-1)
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
  reason?: 'rate_limited'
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
  }, 7000) // the AI itself may take up to 5 s; only slower than that means "waking up"
  if (!res.ok) throw failure(res)
  return res.json()
}
