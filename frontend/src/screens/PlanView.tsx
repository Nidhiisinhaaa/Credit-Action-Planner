import { useEffect, useState } from 'react'
import { fetchPlan, type Action, type ActionType, type Plan, type PlanRequest, type UnpaidItem } from '../api'
import { flattenServerErrors } from '../form'
import { dateLabel, inr, relativeDay } from '../format'
import type { SavedPlan } from '../tracking'
import { Button, Callout, SeverityChip, UtilBar } from '../ui'
import { applyScenario, baseScenario, isBase, type Scenario } from '../whatif'
import { ExplainPanel } from './ExplainPanel'
import { WhatIfPanel } from './WhatIfPanel'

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
  request: PlanRequest
  saved: SavedPlan | null
  onSave: (plan: Plan, scenario: Scenario) => boolean
  onOpenTracker: () => void
  onBack: () => void
  onEdit: () => void
  onRestart: () => void
}

export function PlanView({ plan: basePlan, request, saved, onSave, onOpenTracker, onBack, onEdit, onRestart }: Props) {
  const [scenario, setScenario] = useState<Scenario>(() => baseScenario(request))
  const [plan, setPlan] = useState<Plan>(basePlan)
  const [updating, setUpdating] = useState(false)
  const [whatIfError, setWhatIfError] = useState<string | null>(null)

  // Re-plan on the backend whenever the scenario changes (debounced; stale requests cancelled).
  useEffect(() => {
    setWhatIfError(null)
    if (isBase(scenario, request)) {
      setPlan(basePlan)
      setUpdating(false)
      return
    }
    setUpdating(true)
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const res = await fetchPlan(applyScenario(request, scenario), controller.signal)
        if (res.ok) setPlan(res.plan)
        else setWhatIfError(Object.values(flattenServerErrors(res.errors))[0] ?? "That change didn't work.")
        setUpdating(false)
      } catch (e) {
        if ((e as Error).name === 'AbortError') return
        setWhatIfError(`${(e as Error).message} Showing the last result.`)
        setUpdating(false)
      }
    }, 250)
    return () => { clearTimeout(timer); controller.abort() }
  }, [scenario, request, basePlan])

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

      <WhatIfPanel
        request={request}
        basePlan={basePlan}
        scenario={scenario}
        onChange={setScenario}
        updating={updating}
        error={whatIfError}
      />

      {shortfall && (
        <Callout tone="error" title={`You're ${inr(plan.shortfall)} short of this month's dues`}>
          {plan.unpaid && plan.unpaid.length > 0 && <UnpaidList items={plan.unpaid} />}
          Pay what you can in the order below, and call each lender before the due date. Asking early
          usually goes better than a silent missed payment. A part payment may still be reported as missed.
        </Callout>
      )}

      {plan.actions.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-line bg-surface px-6 py-10 text-center">
          <p className="font-semibold">There's nothing to do this month</p>
          <p className="mt-1 text-sm text-muted">Add a card, a loan or some cash to get a plan.</p>
        </div>
      ) : (
        <ol className={`space-y-4 transition-opacity ${updating ? 'opacity-60' : ''}`} aria-label="Actions, most important first" aria-busy={updating}>
          {plan.actions.map((a) => <ActionCard key={a.rank} action={a} today={plan.today} unpaid={plan.unpaid} />)}
        </ol>
      )}

      <ExplainPanel plan={plan} />

      {plan.notes.length > 0 && (
        <section aria-labelledby="tradeoffs" className="rounded-2xl border border-line bg-surface p-5">
          <h2 id="tradeoffs" className="font-serif text-lg font-semibold">Why this order</h2>
          {plan.notes.map((n) => <p key={n} className="mt-2 text-sm text-muted">{n}</p>)}
        </section>
      )}

      <SavePlan plan={plan} scenario={scenario} saved={saved} updating={updating} onSave={onSave} onOpenTracker={onOpenTracker} />

      <p className="text-xs text-muted">{plan.impact_note}</p>

      <div className="flex flex-wrap gap-3">
        <Button variant="secondary" onClick={onBack}>Back to diagnosis</Button>
        <Button variant="secondary" onClick={onEdit}>Edit my details</Button>
        <Button variant="ghost" onClick={onRestart}>Start over</Button>
      </div>
    </div>
  )
}

function SavePlan({ plan, scenario, saved, updating, onSave, onOpenTracker }: {
  plan: Plan; scenario: Scenario; saved: SavedPlan | null; updating: boolean
  onSave: (plan: Plan, scenario: Scenario) => boolean; onOpenTracker: () => void
}) {
  const [confirming, setConfirming] = useState(false)
  const [failed, setFailed] = useState(false)
  const isSaved = saved !== null && JSON.stringify(saved.plan) === JSON.stringify(plan)

  useEffect(() => { setConfirming(false) }, [plan])

  function save() {
    if (saved && saved.done.length > 0 && !confirming) {
      setConfirming(true)
      return
    }
    setConfirming(false)
    setFailed(!onSave(plan, scenario))
  }

  return (
    <section aria-labelledby="save-title" className="rounded-2xl border border-accent/30 bg-accent-soft p-5 sm:p-6">
      <h2 id="save-title" className="font-serif text-lg font-semibold">
        {isSaved ? 'This is the plan you are tracking' : 'Happy with this plan?'}
      </h2>
      {isSaved ? (
        <>
          <p className="mt-1 text-sm">Tick off steps as you pay them. Your ticks stay in this browser.</p>
          <Button className="mt-3" onClick={onOpenTracker}>Open my tracker</Button>
        </>
      ) : scenario.missEmi ? (
        <p className="mt-1 text-sm">Turn off "Miss an EMI" to save this plan. We don't track plans that skip a payment.</p>
      ) : (
        <>
          <p className="mt-1 text-sm">
            Save it to tick off each step as you pay. Changing the what-if later won't touch your saved plan.
          </p>
          {confirming ? (
            <div className="mt-3 rounded-xl border border-medium/30 bg-surface p-4" role="alertdialog" aria-labelledby="replace-title">
              <p id="replace-title" className="text-sm font-semibold">
                Replace your saved plan? Its {saved!.done.length} ticked {saved!.done.length === 1 ? 'step' : 'steps'} will be cleared.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button onClick={save}>Replace saved plan</Button>
                <Button variant="secondary" onClick={() => setConfirming(false)}>Keep the old one</Button>
              </div>
            </div>
          ) : (
            <Button className="mt-3" onClick={save} disabled={updating}>Use this plan</Button>
          )}
          {failed && <p className="mt-2 text-sm font-medium text-high" role="alert">Your browser didn't allow saving. Tracking needs local storage to be enabled.</p>}
        </>
      )}
    </section>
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

/** Each overdue amount, EMI or minimum due left unpaid, with its amount and date. */
export function UnpaidList({ items }: { items: UnpaidItem[] }) {
  return (
    <ul className="tabular my-2 space-y-1" aria-label="Still unpaid after this plan">
      {items.map((u) => (
        <li key={`${u.account}-${u.kind}`}>
          <span className="font-semibold">{inr(u.unpaid)}</span> {u.kind} on {u.account}
          {Number(u.paid) > 0 && <span className="text-muted"> ({inr(u.paid)} of {inr(u.amount_due)} paid)</span>}
          {' · '}
          {u.kind === 'overdue' ? 'already late' : `due ${dateLabel(u.due_date)}`}
        </li>
      ))}
    </ul>
  )
}

function ActionCard({ action: a, today, unpaid }: { action: Action; today: string; unpaid?: UnpaidItem[] }) {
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

          {a.type === 'contact_lender' && unpaid && unpaid.length > 0 ? (
            <div className="mt-3 text-sm text-muted">
              <p>Still unpaid after this plan:</p>
              <UnpaidList items={unpaid} />
              <p>Call each lender before the due date to ask about a short extension or a payment plan, rather than silently missing the payment.</p>
            </div>
          ) : (
            <p className="mt-3 text-sm text-muted">{a.reason}</p>
          )}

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
