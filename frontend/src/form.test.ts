import { describe, expect, it } from 'vitest'
import type { PlanRequest } from './api'
import { blankCard, cleanMoney, emptyForm, flattenServerErrors, fromRequest, toRequest, validate } from './form'

const sample: PlanRequest = {
  cash_available: '25000',
  cards: [{
    name: 'Rewards card', limit: '80000', balance: '52000', minimum_due: '2600', overdue_amount: '0',
    interest_rate: '36', statement_date: '2027-01-29', due_date: '2027-01-19',
  }],
  loans: [{
    name: 'Two-wheeler loan', emi: '4200', overdue_amount: '4200', overdue_since: '2026-12-18',
    interest_rate: '13', due_date: '2027-01-17',
  }],
  applications_last_6_months: 1,
  report_issues: [],
}

describe('form <-> request', () => {
  it('round-trips a profile', () => {
    const req = toRequest(fromRequest(sample))
    expect(req.cash_available).toBe('25000')
    expect(req.cards[0]).toMatchObject({ name: 'Rewards card', limit: '80000', minimum_due: '2600', overdue_since: null })
    expect(req.loans[0]).toMatchObject({ emi: '4200', overdue_amount: '4200', overdue_since: '2026-12-18' })
  })

  it('strips commas, spaces and ₹ from amounts', () => {
    expect(cleanMoney('₹1,00,000')).toBe('100000')
    expect(cleanMoney(' 25 000 ')).toBe('25000')
    expect(cleanMoney('')).toBe('0')
  })

  it('drops overdue_since when nothing is overdue, and blank report issues', () => {
    const f = fromRequest(sample)
    f.loans[0].overdue_amount = ''
    f.issues = ['  ', 'Closed loan shown as active']
    const req = toRequest(f)
    expect(req.loans[0].overdue_since).toBeNull()
    expect(req.report_issues).toEqual(['Closed loan shown as active'])
  })
})

describe('validate', () => {
  it('flags missing required fields with paths', () => {
    const e = validate(emptyForm())
    expect(e.cash_available).toBeDefined()
    expect(Object.keys(e)).toEqual(expect.arrayContaining([
      'cards.0.name', 'cards.0.limit', 'cards.0.balance', 'cards.0.due_date',
      'cards.0.statement_date', 'cards.0.interest_rate',
    ]))
    expect(e['cards.0.minimum_due']).toBeUndefined() // optional, defaults to 0
  })

  it('catches bad numbers, rates and duplicate names', () => {
    const f = fromRequest(sample)
    f.cash = 'twenty'
    f.cards[0].interest_rate = '250'
    f.cards.push({ ...blankCard(), name: 'rewards CARD' })
    const e = validate(f)
    expect(e.cash_available).toMatch(/number of rupees/)
    expect(e['cards.0.interest_rate']).toMatch(/100%/)
    expect(e['cards.1.name']).toMatch(/different name/)
  })

  it('passes a valid profile', () => {
    expect(validate(fromRequest(sample))).toEqual({})
  })
})

describe('flattenServerErrors', () => {
  it('maps DRF nested errors to dotted paths', () => {
    expect(flattenServerErrors({
      cash_available: ['Enter the cash available this month.'],
      cards: [{}, { balance: ["The balance can't be negative."] }],
      report_issues: { 0: ['Describe the issue or remove it.'] },
      non_field_errors: ['Something else'],
    })).toEqual({
      cash_available: 'Enter the cash available this month.',
      'cards.1.balance': "The balance can't be negative.",
      'report_issues.0': 'Describe the issue or remove it.',
      non_field_errors: 'Something else',
    })
  })
})

describe('moneyInput (fields already show a ₹ prefix)', () => {
  it('drops a typed or pasted rupee sign, so the field never shows "₹ ₹50,000"', async () => {
    const { moneyInput } = await import('./form')
    expect(moneyInput('₹50,000')).toBe('50,000')
    expect(moneyInput('₹ 50,000')).toBe('50,000')
    expect(moneyInput('50000')).toBe('50000')
    expect(cleanMoney(moneyInput('₹1,00,000'))).toBe('100000')
  })
})
