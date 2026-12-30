import type { ReactNode } from 'react'
import type { Severity } from './api'
import { pct } from './format'

export function Button({
  children, variant = 'primary', className = '', ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' }) {
  const styles = {
    primary: 'bg-accent text-white hover:bg-accent-strong disabled:opacity-60',
    secondary: 'bg-surface text-ink border border-line hover:border-accent hover:text-accent',
    ghost: 'text-accent hover:bg-accent-soft',
  }[variant]
  return (
    <button
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-[15px] font-semibold transition-colors disabled:cursor-not-allowed ${styles} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}

/** Pass a label only when no visible text sits next to the spinner. */
export function Spinner({ label }: { label?: string }) {
  return (
    <span role={label ? 'status' : undefined} className="inline-flex items-center gap-2">
      <span aria-hidden className="size-4 animate-spin rounded-full border-2 border-current border-r-transparent" />
      {label && <span className="sr-only">{label}</span>}
    </span>
  )
}

const severityStyle: Record<Severity, string> = {
  High: 'bg-high-soft text-high',
  Medium: 'bg-medium-soft text-medium',
  Low: 'bg-low-soft text-low',
}

export function SeverityChip({ level, suffix = '' }: { level: Severity; suffix?: string }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${severityStyle[level]}`}>
      {level}{suffix}
    </span>
  )
}

/** Utilisation bar with a 30% guide line. Shows "before" as a faint bar behind "after". */
export function UtilBar({ before, after, label }: { before: string | null; after: string | null; label?: string }) {
  if (before === null || after === null) return null
  const b = Math.min(Number(before), 100)
  const a = Math.min(Number(after), 100)
  const good = Number(after) <= 30
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between text-sm">
        <span className="text-muted">{label ?? 'Card usage'}</span>
        <span className="tabular font-semibold">
          {pct(before)} <span aria-hidden className="text-muted">→</span>
          <span className="sr-only"> to </span> <span className={good ? 'text-accent' : ''}>{pct(after)}</span>
        </span>
      </div>
      <div
        className="relative h-2.5 overflow-hidden rounded-full bg-line"
        role="img"
        aria-label={`Usage goes from ${pct(before)} to ${pct(after)}. Guide line at 30%.`}
      >
        <div className="absolute inset-y-0 left-0 rounded-full bg-ink/15" style={{ width: `${b}%` }} />
        <div className={`absolute inset-y-0 left-0 rounded-full ${good ? 'bg-accent' : 'bg-ink/70'}`} style={{ width: `${a}%` }} />
        <div className="absolute inset-y-0 w-0.5 bg-surface" style={{ left: '30%' }} />
      </div>
      <div className="relative mt-1 h-4 text-[11px] text-muted">
        <span className="absolute -translate-x-1/2" style={{ left: '30%' }}>30%</span>
      </div>
    </div>
  )
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-surface p-5 sm:p-6 ${className}`}>{children}</div>
}

export function Callout({ tone = 'info', title, children }: { tone?: 'info' | 'warn' | 'error'; title?: string; children: ReactNode }) {
  const styles = {
    info: 'border-accent/30 bg-accent-soft text-ink',
    warn: 'border-medium/30 bg-medium-soft text-ink',
    error: 'border-high/30 bg-high-soft text-ink',
  }[tone]
  return (
    <div className={`rounded-xl border px-4 py-3 text-sm ${styles}`} role={tone === 'error' ? 'alert' : undefined}>
      {title && <p className="font-semibold">{title}</p>}
      <div className={title ? 'mt-0.5' : ''}>{children}</div>
    </div>
  )
}

interface FieldProps extends React.InputHTMLAttributes<HTMLInputElement> {
  id: string
  label: string
  hint?: string
  error?: string
  prefix?: string
}

export function Field({ id, label, hint, error, prefix, className = '', ...input }: FieldProps) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">{label}</label>
      <div className={`flex items-center rounded-lg border bg-surface focus-within:border-accent ${error ? 'border-high' : 'border-line'}`}>
        {prefix && <span className="pl-3 text-muted" aria-hidden>{prefix}</span>}
        <input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className="tabular min-h-11 w-full min-w-0 rounded-lg bg-transparent px-3 py-2 text-[15px] outline-none"
          {...input}
        />
      </div>
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="mt-1 text-xs font-medium text-high">{error}</p>}
    </div>
  )
}

export function Footer() {
  return (
    <footer className="mt-16 border-t border-line py-8 text-sm text-muted">
      <p className="font-semibold text-ink">Educational tool, not financial advice.</p>
      <p className="mt-1">
        Impact labels are our own estimates. Credit bureaus don't publish their formulas, so we never
        predict a score or points. We never ask for PAN, Aadhaar, card numbers or bank logins, and
        nothing you enter is saved on our server. "Explain simply" sends a trimmed copy of your plan
        to Groq, an outside AI service: step types and order only, with account names replaced by
        labels like "Card 1", and no amounts or dates.
      </p>
    </footer>
  )
}
