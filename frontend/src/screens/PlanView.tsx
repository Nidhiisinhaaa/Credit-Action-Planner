import type { Action, ActionType, Plan } from '../api'
import { dateLabel, inr, relativeDay } from '../format'
import { Button, Callout, SeverityChip, UtilBar } from '../ui'

const typeLabel: Record<ActionType, string> = {
  pay_overdue: 'Clear overdue',
  pay_due: 'Pay on time',
  reduce_utilisation: 'Lower card usage',
  contact_lender: 'Talk to your lender',
  raise_dispute: 'Fix your report',
  pause_applications: 'Hold off',
  use_leftover: 'Left over',
}

interface Props {
  plan: Plan
  onBack: () => void
  onEdit: () => void
  onRestart: () => void
}

export function PlanView({ plan, onBack, onEdit, onRestart }: Props) {
  const shortfall = Number(plan.shortfall) > 0
  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-semibold tracking-wide text-accent uppercase">Step 2 of 2 · Your plan</p>
        <h1 className="mt-2 font-serif text-3xl leading-tight font-semibold sm:text-4xl">
          What to do with your <span className="tabular whitespace-nowrap">{inr(plan.cash_available)}</span>
        </h1>
        <p className="mt-2 text-muted">Do these in order. Each step has a date and the reason behind it.</p>
      </header>

      <Summary plan={plan} />

      {shortfall && (
        <Callout tone="error" title={`You're ${inr(plan.shortfall)} short of this month's dues`}>
          Pay what you can in the order below, and call your lender before the due date. Asking early
          usually goes better than a silent missed payment.
        </Callout>
      )}

      {plan.actions.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-line bg-surface px-6 py-10 text-center">
          <p className="font-semibold">There's nothing to do this month</p>
          <p className="mt-1 text-sm text-muted">Add a card, a loan or some cash to get a plan.</p>
        </div>
      ) : (
        <ol className="space-y-4" aria-label="Actions, most important first">
          {plan.actions.map((a) => <ActionCard key={a.rank} action={a} today={plan.today} />)}
        </ol>
      )}

      {plan.notes.length > 0 && (
        <section aria-labelledby="tradeoffs" className="rounded-2xl border border-line bg-surface p-5">
          <h2 id="tradeoffs" className="font-serif text-lg font-semibold">Why this order</h2>
          {plan.notes.map((n) => <p key={n} className="mt-2 text-sm text-muted">{n}</p>)}
        </section>
      )}

      <p className="text-xs text-muted">{plan.impact_note}</p>

      <div className="flex flex-wrap gap-3">
        <Button variant="secondary" onClick={onBack}>Back to diagnosis</Button>
        <Button variant="secondary" onClick={onEdit}>Edit my details</Button>
        <Button variant="ghost" onClick={onRestart}>Start over</Button>
      </div>
    </div>
  )
}

function Summary({ plan }: { plan: Plan }) {
  const shortfall = Number(plan.shortfall) > 0
  return (
    <section aria-label="Plan summary" className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <dl className="tabular grid grid-cols-3 gap-3">
        <Stat label="Planned" value={inr(plan.allocated)} />
        <Stat label="Left over" value={inr(plan.unallocated)} />
        <Stat label="Short by" value={shortfall ? inr(plan.shortfall) : '₹0'} tone={shortfall ? 'text-high' : undefined} />
      </dl>
      {plan.overall_utilisation_before !== null && (
        <div className="mt-5 border-t border-line pt-4">
          <UtilBar label="Overall card usage" before={plan.overall_utilisation_before} after={plan.overall_utilisation_after} />
        </div>
      )}
    </section>
  )
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`text-lg font-semibold sm:text-xl ${tone ?? ''}`}>{value}</dd>
    </div>
  )
}

function ActionCard({ action: a, today }: { action: Action; today: string }) {
  const isPayment = ['pay_overdue', 'pay_due', 'reduce_utilisation'].includes(a.type)
  return (
    <li className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <div className="flex gap-4">
        <span aria-hidden className="tabular flex size-9 shrink-0 items-center justify-center rounded-full bg-accent-soft font-semibold text-accent">
          {a.rank}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <p className="text-xs font-semibold tracking-wide text-muted uppercase">{typeLabel[a.type]}</p>
            <SeverityChip level={a.impact} suffix=" impact" />
          </div>
          <h2 className="mt-1.5 text-lg leading-snug font-semibold">
            <span className="sr-only">Step {a.rank}: </span>{a.title}
          </h2>

          <div className="tabular mt-3 flex flex-wrap items-baseline gap-x-6 gap-y-2">
            {a.amount !== null && (
              <p>
                <span className="block text-xs text-muted">{isPayment ? 'Pay' : 'Amount'}</span>
                <span className="text-2xl font-semibold">{inr(a.amount)}</span>
              </p>
            )}
            <p>
              <span className="block text-xs text-muted">Do by</span>
              {a.do_by_date ? (
                <span className="font-semibold">
                  {dateLabel(a.do_by_date)} <span className="font-normal text-muted">· {relativeDay(today, a.do_by_date)}</span>
                </span>
              ) : (
                <span className="font-semibold">Whenever suits you</span>
              )}
            </p>
          </div>

          <p className="mt-3 text-sm text-muted">{a.reason}</p>

          {a.utilisation_before !== null && a.utilisation_before !== a.utilisation_after && (
            <div className="mt-4">
              <UtilBar label={`${a.account} usage`} before={a.utilisation_before} after={a.utilisation_after} />
            </div>
          )}
        </div>
      </div>
    </li>
  )
}
