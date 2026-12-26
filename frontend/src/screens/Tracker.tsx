import { useState } from 'react'
import { dateLabel, daysBetween, inr, todayISO } from '../format'
import { progress, type SavedPlan } from '../tracking'
import { Button, Callout } from '../ui'

interface Props {
  saved: SavedPlan | null
  onToggle: (rank: number) => void
  onRemove: () => void
  onBackToPlan?: () => void
  onStart: () => void
}

export function Tracker({ saved, onToggle, onRemove, onBackToPlan, onStart }: Props) {
  const [confirmRemove, setConfirmRemove] = useState(false)

  if (!saved) {
    return (
      <div className="space-y-6">
        <h1 className="font-serif text-3xl font-semibold">Your tracker</h1>
        <div className="rounded-2xl border border-dashed border-line bg-surface px-6 py-10 text-center">
          <p className="font-semibold">Nothing saved yet</p>
          <p className="mt-1 text-sm text-muted">Build a plan, then tap "Use this plan" to track it here.</p>
          <Button className="mt-4" onClick={onStart}>Build a plan</Button>
        </div>
      </div>
    )
  }

  const { plan } = saved
  const p = progress(saved)
  const today = todayISO()
  const allDone = p.total > 0 && p.doneCount === p.total
  const savedOn = dateLabel(todayISO(new Date(saved.savedAt)))

  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-semibold tracking-wide text-accent uppercase">Your tracker</p>
        <h1 className="mt-2 font-serif text-3xl font-semibold">
          Plan for <span className="tabular">{inr(plan.cash_available)}</span>
        </h1>
        <p className="mt-2 text-muted">Saved on {savedOn}. Ticks are kept in this browser only.</p>
      </header>

      <section aria-label="Progress" className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
        <div className="tabular flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-lg font-semibold">{p.doneCount} of {p.total} steps done</p>
          {p.toPay > 0 && <p className="text-sm text-muted">{inr(p.paid)} of {inr(p.toPay)} paid</p>}
        </div>
        <div
          className="mt-3 h-2.5 overflow-hidden rounded-full bg-line"
          role="progressbar"
          aria-label="Steps done"
          aria-valuemin={0}
          aria-valuemax={p.total}
          aria-valuenow={p.doneCount}
        >
          <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${p.total ? (p.doneCount / p.total) * 100 : 0}%` }} />
        </div>
      </section>

      {allDone && (
        <Callout title="Every step is done">
          Nicely handled. Next month, come back with your new statements and build a fresh plan.
        </Callout>
      )}

      <ol className="space-y-3">
        {plan.actions.map((a) => {
          const done = saved.done.includes(a.rank)
          const id = `step-${a.rank}`
          const late = !done && a.do_by_date !== null && daysBetween(today, a.do_by_date) < 0
          return (
            <li key={a.rank} className={`rounded-2xl border bg-surface p-4 sm:p-5 ${done ? 'border-accent/40' : 'border-line'}`}>
              <div className="flex items-start gap-4">
                <input
                  id={id}
                  type="checkbox"
                  checked={done}
                  onChange={() => onToggle(a.rank)}
                  className="mt-0.5 size-6 shrink-0 cursor-pointer accent-[var(--color-accent)]"
                />
                <label htmlFor={id} className="min-w-0 flex-1 cursor-pointer">
                  <span className={`block font-semibold ${done ? 'text-muted line-through' : ''}`}>
                    <span className="tabular text-muted">{a.rank}.</span> {a.title}
                  </span>
                  <span className="tabular mt-1 block text-sm text-muted">
                    {a.amount !== null && <>{inr(a.amount)} · </>}
                    {a.do_by_date
                      ? late
                        ? <span className="font-medium text-high">Was due {dateLabel(a.do_by_date)}</span>
                        : <>By {dateLabel(a.do_by_date)}</>
                      : 'No deadline'}
                    {done && <span className="font-medium text-accent"> · Done</span>}
                  </span>
                </label>
              </div>
            </li>
          )
        })}
      </ol>

      <div className="flex flex-wrap gap-3">
        {onBackToPlan && <Button variant="secondary" onClick={onBackToPlan}>Back to plan</Button>}
        {confirmRemove ? (
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-high/30 bg-high-soft px-4 py-2" role="alertdialog" aria-label="Confirm removing saved plan">
            <span className="text-sm font-medium">Remove the saved plan and its ticks?</span>
            <Button variant="secondary" onClick={() => { setConfirmRemove(false); onRemove() }}>Remove</Button>
            <Button variant="ghost" onClick={() => setConfirmRemove(false)}>Cancel</Button>
          </div>
        ) : (
          <Button variant="ghost" onClick={() => setConfirmRemove(true)}>Remove saved plan</Button>
        )}
      </div>
    </div>
  )
}
