// What-if scenarios. The backend engine does all the planning; this file only
// changes the request we send it.
import type { PlanRequest } from './api'

export interface Scenario {
  cash: number
  missEmi: boolean
  newCard: boolean
}

export const baseScenario = (req: PlanRequest): Scenario => ({
  cash: Number(req.cash_available), missEmi: false, newCard: false,
})

export const isBase = (s: Scenario, req: PlanRequest) =>
  s.cash === Number(req.cash_available) && !s.missEmi && !s.newCard

/** The EMI a user would most likely skip: the earliest-due loan with an EMI this month. */
export function emiToMiss(req: PlanRequest): { name: string; emi: string } | null {
  const loans = req.loans.filter((l) => Number(l.emi) > 0)
  if (!loans.length) return null
  const first = [...loans].sort((a, b) => a.due_date.localeCompare(b.due_date))[0]
  return { name: first.name, emi: first.emi }
}

/** Apply a scenario: change cash, drop one EMI from this month, or add one application. */
export function applyScenario(req: PlanRequest, s: Scenario): PlanRequest {
  const skip = s.missEmi ? emiToMiss(req)?.name : undefined
  return {
    ...req,
    cash_available: String(Math.max(0, Math.round(s.cash))),
    loans: req.loans.map((l) => (l.name === skip ? { ...l, emi: '0' } : l)),
    applications_last_6_months: req.applications_last_6_months + (s.newCard ? 1 : 0),
  }
}

/** Slider range: up to double the cash (at least +₹20,000), rounded up to ₹5,000. */
export function sliderMax(baseCash: number): number {
  const target = Math.max(baseCash * 2, baseCash + 20000)
  return Math.ceil(target / 5000) * 5000
}

export const SLIDER_STEP = 500
