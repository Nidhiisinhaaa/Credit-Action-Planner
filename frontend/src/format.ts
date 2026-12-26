// Display helpers. Indian grouping (₹1,00,000) via the en-IN locale.

const whole = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 0,
})
const withPaise = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2,
})

/** "100000.00" -> "₹1,00,000"; "1234.50" -> "₹1,234.50". */
export function inr(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const n = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(n)) return '—'
  return Number.isInteger(Math.round(n * 100) / 100) ? whole.format(n) : withPaise.format(n)
}

/** "90.0" -> "90%"; "61.8" -> "61.8%". */
export function pct(value: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${Number(value)}%`
}

/** Parse YYYY-MM-DD as a local calendar date (no timezone shift). */
export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

const shortDate = new Intl.DateTimeFormat('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })

/** "2027-01-07" -> "Thu, 7 Jan" */
export function dateLabel(iso: string): string {
  return shortDate.format(parseISODate(iso))
}

export function daysBetween(fromISO: string, toISO: string): number {
  const ms = parseISODate(toISO).getTime() - parseISODate(fromISO).getTime()
  return Math.round(ms / 86_400_000)
}

/** Relative wording for a do-by date, from the plan's own "today". */
export function relativeDay(todayISO: string, iso: string): string {
  const n = daysBetween(todayISO, iso)
  if (n <= 0) return 'today'
  if (n === 1) return 'tomorrow'
  return `in ${n} days`
}

/** Local date as YYYY-MM-DD (for date inputs). */
export function todayISO(now = new Date()): string {
  const p = (x: number) => String(x).padStart(2, '0')
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`
}
