import type { Plan } from '../api'
import { inr, pct } from '../format'
import { Button, Callout, SeverityChip } from '../ui'

interface Props {
  plan: Plan
  profileNote?: string
  onNext: () => void
  onEdit: () => void
}

export function Diagnosis({ plan, profileNote, onNext, onEdit }: Props) {
  const items = plan.diagnosis
  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-semibold tracking-wide text-accent uppercase">Step 1 of 2 · Diagnosis</p>
        <h1 className="mt-2 font-serif text-3xl font-semibold">
          {items.length ? "What's holding your credit back" : 'Nothing stands out'}
        </h1>
        <p className="mt-2 text-muted">
          {items.length
            ? 'Most serious first. Each item comes with the reason it matters.'
            : 'No overdue amounts, high card usage, burst of applications or report errors in what you entered.'}
        </p>
      </header>

      {profileNote && <Callout title="About this sample">{profileNote}</Callout>}

      <dl className="tabular grid grid-cols-2 gap-3 sm:max-w-md">
        <div className="rounded-xl border border-line bg-surface px-4 py-3">
          <dt className="text-xs text-muted">Cash this month</dt>
          <dd className="text-lg font-semibold">{inr(plan.cash_available)}</dd>
        </div>
        <div className="rounded-xl border border-line bg-surface px-4 py-3">
          <dt className="text-xs text-muted">Overall card usage</dt>
          <dd className="text-lg font-semibold">{pct(plan.overall_utilisation_before)}</dd>
        </div>
      </dl>

      {items.length > 0 && (
        <ol className="space-y-3">
          {items.map((d, i) => (
            <li key={`${d.code}-${i}`} className="flex gap-4 rounded-2xl border border-line bg-surface p-5">
              <span aria-hidden className="tabular font-serif text-2xl leading-none font-semibold text-muted">{i + 1}</span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-semibold">{d.issue}</h2>
                  <SeverityChip level={d.severity} />
                </div>
                <p className="mt-1.5 text-sm text-muted">{d.reason}</p>
              </div>
            </li>
          ))}
        </ol>
      )}

      <p className="text-xs text-muted">Severity labels are our own estimate of how much each item matters, not a bureau figure.</p>

      <div className="flex flex-wrap gap-3">
        <Button onClick={onNext}>See my plan</Button>
        <Button variant="secondary" onClick={onEdit}>Edit my details</Button>
      </div>
    </div>
  )
}
