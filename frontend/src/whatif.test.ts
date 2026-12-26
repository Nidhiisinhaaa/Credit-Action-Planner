import { describe, expect, it } from 'vitest'
import type { PlanRequest } from './api'
import { applyScenario, baseScenario, emiToMiss, isBase, sliderMax } from './whatif'

const req: PlanRequest = {
  cash_available: '25000',
  cards: [],
  loans: [
    { name: 'Car loan', emi: '9000', overdue_amount: '0', due_date: '2027-01-20', interest_rate: '10' },
    { name: 'Bike loan', emi: '4200', overdue_amount: '4200', due_date: '2027-01-10', interest_rate: '13' },
    { name: 'Closed EMI', emi: '0', overdue_amount: '500', due_date: '2027-01-01', interest_rate: '12' },
  ],
  applications_last_6_months: 2,
  report_issues: [],
}

describe('scenarios', () => {
  it('base scenario changes nothing', () => {
    const s = baseScenario(req)
    expect(isBase(s, req)).toBe(true)
    expect(applyScenario(req, s)).toEqual(req)
  })

  it('cash slider only changes cash', () => {
    const out = applyScenario(req, { ...baseScenario(req), cash: 30500 })
    expect(out.cash_available).toBe('30500')
    expect(out.loans).toEqual(req.loans)
  })

  it('miss an EMI drops the earliest-due EMI only, keeping overdue', () => {
    expect(emiToMiss(req)).toEqual({ name: 'Bike loan', emi: '4200' })
    const out = applyScenario(req, { ...baseScenario(req), missEmi: true })
    expect(out.loans.find((l) => l.name === 'Bike loan')).toMatchObject({ emi: '0', overdue_amount: '4200' })
    expect(out.loans.find((l) => l.name === 'Car loan')?.emi).toBe('9000')
  })

  it('miss an EMI does nothing without loans', () => {
    const noLoans = { ...req, loans: [] }
    expect(emiToMiss(noLoans)).toBeNull()
    expect(applyScenario(noLoans, { ...baseScenario(noLoans), missEmi: true }).loans).toEqual([])
  })

  it('new card adds one application', () => {
    expect(applyScenario(req, { ...baseScenario(req), newCard: true }).applications_last_6_months).toBe(3)
  })

  it('does not mutate the original request', () => {
    applyScenario(req, { cash: 1, missEmi: true, newCard: true })
    expect(req.cash_available).toBe('25000')
    expect(req.loans[1].emi).toBe('4200')
  })

  it('slider max is roomy and round', () => {
    expect(sliderMax(20000)).toBe(40000)
    expect(sliderMax(5000)).toBe(25000)
    expect(sliderMax(0)).toBe(20000)
    expect(sliderMax(23300)).toBe(50000)
  })
})
