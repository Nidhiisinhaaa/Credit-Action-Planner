// Tracking: one saved plan in localStorage. Only an explicitly saved plan ("Use this
// plan") is tracked, so moving the what-if slider never touches ticked actions.
import type { Plan } from './api'
import type { Scenario } from './whatif'

export interface SavedPlan {
  version: 1
  savedAt: string // ISO timestamp
  plan: Plan
  scenario: Scenario
  done: number[] // ranks of ticked actions
}

export const STORAGE_KEY = 'credit-action-planner.saved-plan.v1'

type Store = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>

function store(): Store | null {
  try {
    return window.localStorage
  } catch {
    return null // private mode, blocked storage, or no window (tests)
  }
}

export function loadSaved(s: Store | null = store()): SavedPlan | null {
  try {
    const raw = s?.getItem(STORAGE_KEY)
    if (!raw) return null
    const data = JSON.parse(raw) as SavedPlan
    if (data?.version !== 1 || !Array.isArray(data.plan?.actions) || !Array.isArray(data.done)) return null
    return data
  } catch {
    return null
  }
}

/** Returns false if the browser refused to store it (the UI says so). */
export function writeSaved(saved: SavedPlan | null, s: Store | null = store()): boolean {
  try {
    if (!s) return false
    if (saved === null) s.removeItem(STORAGE_KEY)
    else s.setItem(STORAGE_KEY, JSON.stringify(saved))
    return true
  } catch {
    return false
  }
}

export function newSaved(plan: Plan, scenario: Scenario, now = new Date()): SavedPlan {
  return { version: 1, savedAt: now.toISOString(), plan, scenario, done: [] }
}

export function toggleDone(saved: SavedPlan, rank: number): SavedPlan {
  const done = saved.done.includes(rank)
    ? saved.done.filter((r) => r !== rank)
    : [...saved.done, rank].sort((a, b) => a - b)
  return { ...saved, done }
}

const PAYMENTS = new Set(['pay_overdue', 'pay_due', 'reduce_utilisation'])

export function progress(saved: SavedPlan) {
  const actions = saved.plan.actions
  const doneSet = new Set(saved.done)
  const payments = actions.filter((a) => PAYMENTS.has(a.type))
  const sum = (xs: typeof actions) => xs.reduce((t, a) => t + Number(a.amount ?? 0), 0)
  return {
    doneCount: actions.filter((a) => doneSet.has(a.rank)).length,
    total: actions.length,
    paid: sum(payments.filter((a) => doneSet.has(a.rank))),
    toPay: sum(payments),
  }
}
