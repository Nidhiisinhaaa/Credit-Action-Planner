// Form state is all strings (what the inputs hold). Conversion and light client-side
// checks live here; the server stays the source of truth for validation.
import type { CardIn, LoanIn, PlanRequest, ServerErrors } from './api'

export interface CardForm {
  key: number
  name: string
  limit: string
  balance: string
  minimum_due: string
  overdue_amount: string
  overdue_since: string
  due_date: string
  statement_date: string
  interest_rate: string
}

export interface LoanForm {
  key: number
  name: string
  emi: string
  overdue_amount: string
  overdue_since: string
  due_date: string
  interest_rate: string
}

export interface FormState {
  cash: string
  cards: CardForm[]
  loans: LoanForm[]
  applications: string
  issues: string[]
}

/** Field errors keyed by path, e.g. "cards.0.balance" or "cash_available". */
export type FieldErrors = Record<string, string>

let nextKey = 1
const key = () => nextKey++

export const blankCard = (): CardForm => ({
  key: key(), name: '', limit: '', balance: '', minimum_due: '', overdue_amount: '',
  overdue_since: '', due_date: '', statement_date: '', interest_rate: '',
})

export const blankLoan = (): LoanForm => ({
  key: key(), name: '', emi: '', overdue_amount: '', overdue_since: '', due_date: '',
  interest_rate: '',
})

export const emptyForm = (): FormState => ({
  cash: '', cards: [blankCard()], loans: [], applications: '0', issues: [],
})

const trimZero = (v: string) => {
  const n = Number(v)
  return Number.isFinite(n) && n === 0 ? '' : String(n)
}

export function fromRequest(req: PlanRequest): FormState {
  return {
    cash: String(Number(req.cash_available)),
    cards: req.cards.map((c) => ({
      key: key(), name: c.name, limit: String(Number(c.limit)), balance: String(Number(c.balance)),
      minimum_due: trimZero(c.minimum_due), overdue_amount: trimZero(c.overdue_amount),
      overdue_since: c.overdue_since ?? '', due_date: c.due_date, statement_date: c.statement_date,
      interest_rate: String(Number(c.interest_rate)),
    })),
    loans: req.loans.map((l) => ({
      key: key(), name: l.name, emi: trimZero(l.emi), overdue_amount: trimZero(l.overdue_amount),
      overdue_since: l.overdue_since ?? '', due_date: l.due_date,
      interest_rate: String(Number(l.interest_rate)),
    })),
    applications: String(req.applications_last_6_months),
    issues: [...req.report_issues],
  }
}

/** Money inputs already show a ₹ prefix, so a typed or pasted "₹" is dropped (no "₹ ₹50,000"). */
export const moneyInput = (v: string) => v.replace(/₹\s*/g, '')

/** "1,00,000" -> "100000"; blank -> fallback. */
export function cleanMoney(v: string, fallback = '0'): string {
  const s = v.replace(/[,\s₹]/g, '')
  return s === '' ? fallback : s
}

export function toRequest(form: FormState): PlanRequest {
  const cards: CardIn[] = form.cards.map((c) => ({
    name: c.name.trim(),
    limit: cleanMoney(c.limit, ''),
    balance: cleanMoney(c.balance, ''),
    minimum_due: cleanMoney(c.minimum_due),
    overdue_amount: cleanMoney(c.overdue_amount),
    overdue_since: Number(cleanMoney(c.overdue_amount)) > 0 && c.overdue_since ? c.overdue_since : null,
    due_date: c.due_date,
    statement_date: c.statement_date,
    interest_rate: cleanMoney(c.interest_rate, ''),
  }))
  const loans: LoanIn[] = form.loans.map((l) => ({
    name: l.name.trim(),
    emi: cleanMoney(l.emi),
    overdue_amount: cleanMoney(l.overdue_amount),
    overdue_since: Number(cleanMoney(l.overdue_amount)) > 0 && l.overdue_since ? l.overdue_since : null,
    due_date: l.due_date,
    interest_rate: cleanMoney(l.interest_rate, ''),
  }))
  return {
    cash_available: cleanMoney(form.cash, ''),
    cards,
    loans,
    applications_last_6_months: Number(form.applications.trim() || '0'),
    report_issues: form.issues.map((s) => s.trim()).filter(Boolean),
  }
}

const isAmount = (s: string) => /^\d+(\.\d{1,2})?$/.test(s)

/** Quick checks so obvious mistakes are caught before a round trip. */
export function validate(form: FormState): FieldErrors {
  const req = toRequest(form)
  const e: FieldErrors = {}
  const money = (path: string, value: string, label: string, required = true) => {
    if (value === '') {
      if (required) e[path] = `Enter the ${label}.`
    } else if (value.startsWith('-')) {
      e[path] = `The ${label} can't be negative.`
    } else if (!isAmount(value)) {
      e[path] = `Enter the ${label} as a number of rupees, e.g. 25000.`
    }
  }
  const rate = (path: string, value: string) => {
    if (value === '') e[path] = 'Enter the interest rate (% a year).'
    else if (!/^\d+(\.\d{1,2})?$/.test(value)) e[path] = 'Enter the interest rate as a number, e.g. 36.'
    else if (Number(value) > 100) e[path] = 'The interest rate should be 100% a year or less.'
  }
  const date = (path: string, value: string, label: string) => {
    if (!value) e[path] = `Enter the ${label}.`
  }

  money('cash_available', req.cash_available, 'cash available this month')
  const names = new Map<string, string>()
  const checkName = (path: string, name: string) => {
    if (!name) e[path] = "Give this account a name, e.g. 'HDFC card'."
    else if (names.has(name.toLowerCase())) e[path] = 'Each card and loan needs a different name.'
    names.set(name.toLowerCase(), path)
  }
  req.cards.forEach((c, i) => {
    const p = `cards.${i}.`
    checkName(p + 'name', c.name)
    money(p + 'limit', c.limit, 'credit limit')
    money(p + 'balance', c.balance, 'balance')
    money(p + 'minimum_due', c.minimum_due, 'minimum due')
    money(p + 'overdue_amount', c.overdue_amount, 'overdue amount')
    date(p + 'due_date', c.due_date, 'due date')
    date(p + 'statement_date', c.statement_date, 'statement date')
    rate(p + 'interest_rate', c.interest_rate)
  })
  req.loans.forEach((l, i) => {
    const p = `loans.${i}.`
    checkName(p + 'name', l.name)
    money(p + 'emi', l.emi, 'EMI')
    money(p + 'overdue_amount', l.overdue_amount, 'overdue amount')
    date(p + 'due_date', l.due_date, 'due date')
    rate(p + 'interest_rate', l.interest_rate)
  })
  const apps = form.applications.trim()
  if (apps !== '' && !/^\d+$/.test(apps)) {
    e.applications_last_6_months = 'Enter the number of applications as a whole number.'
  }
  return e
}

/** Flatten DRF's nested errors into dotted paths, first message per field. */
export function flattenServerErrors(errors: ServerErrors, prefix = ''): FieldErrors {
  const out: FieldErrors = {}
  const walk = (value: unknown, path: string) => {
    if (Array.isArray(value)) {
      if (value.length && value.every((v) => typeof v === 'string')) {
        out[path || 'non_field_errors'] = value[0] as string
      } else {
        value.forEach((v, i) => walk(v, path ? `${path}.${i}` : String(i)))
      }
    } else if (value && typeof value === 'object') {
      for (const [k, v] of Object.entries(value)) walk(v, path ? `${path}.${k}` : k)
    } else if (typeof value === 'string') {
      out[path || 'non_field_errors'] = value
    }
  }
  walk(errors, prefix)
  return out
}
