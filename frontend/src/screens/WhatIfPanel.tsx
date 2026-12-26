import { useId, type Dispatch, type SetStateAction } from 'react'
import type { Plan, PlanRequest } from '../api'
import { inr, pct } from '../format'
import { Callout, Spinner } from '../ui'
import { SLIDER_STEP, baseScenario, emiToMiss, isBase, sliderMax, type Scenario } from '../whatif'

interface Props {
  request: PlanRequest
  basePlan: Plan
  scenario: Scenario
  onChange: Dispatch<SetStateAction<Scenario>>
  updating: boolean
  error: string | null
}

export function WhatIfPanel({ request, basePlan, scenario, onChange, updating, error }: Props) {
  const sliderId = useId()
  const baseCash = Number(request.cash_available)
  const max = Math.max(sliderMax(baseCash), scenario.cash)
  const emi = emiToMiss(request)
  const changed = !isBase(scenario, request)

  return (
    <section aria-labelledby="whatif-title" className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 id="whatif-title" className="font-serif text-lg font-semibold">What if…</h2>
          <p className="text-sm text-muted">Try a different amount or choice. The plan below updates.</p>
        </div>
        {changed && (
          <button
            type="button"
            onClick={() => onChange(baseScenario(request))}
            className="min-h-11 shrink-0 rounded-lg px-3 text-sm font-semibold text-accent hover:bg-accent-soft"
          >
            Reset
          </button>
        )}
      </div>

      <div className="mt-5">
        <div className="flex items-baseline justify-between gap-3">
          <label htmlFor={sliderId} className="text-sm font-medium">Cash this month</label>
          <output htmlFor={sliderId} className="tabular text-2xl font-semibold">{inr(scenario.cash)}</output>
        </div>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={max}
          step={SLIDER_STEP}
          value={scenario.cash}
          aria-valuetext={inr(scenario.cash)}
          onChange={(e) => { const cash = Number(e.target.value); onChange((s) => ({ ...s, cash })) }}
          className="mt-3 h-11 w-full cursor-pointer accent-[var(--color-accent)]"
        />
        <div className="tabular flex justify-between text-xs text-muted">
          <span>₹0</span>
          <span>Your amount: {inr(baseCash)}</span>
          <span>{inr(max)}</span>
        </div>
      </div>

      <div className="mt-5 space-y-3">
        <Toggle
          label="Miss an EMI this month"
          detail={emi ? `Skip the ${inr(emi.emi)} EMI on ${emi.name}` : 'No loan EMIs in this plan'}
          checked={scenario.missEmi}
          disabled={!emi}
          onChange={(v) => onChange((s) => ({ ...s, missEmi: v }))}
        />
        {scenario.missEmi && emi && (
          <Callout tone="error" title="High risk: we don't recommend this">
            A missed EMI is usually reported to the credit bureaus as a late payment and stays in your
            repayment history for years. Lenders generally treat it as far more serious than high card
            usage, so the {inr(emi.emi)} it frees up is very unlikely to be worth it. You would still owe
            it, often with a late fee.
          </Callout>
        )}

        <Toggle
          label="Apply for a new card"
          detail="One more application in the last 6 months"
          checked={scenario.newCard}
          onChange={(v) => onChange((s) => ({ ...s, newCard: v }))}
        />
        {scenario.newCard && (
          <Callout tone="warn" title="Things to weigh before applying">
            Each application usually means a hard enquiry, and several close together can make lenders
            cautious. A new card adds to your total limit, which can lower your overall usage, but only if
            it's approved and you don't spend on it. If you've applied recently, waiting a few months is
            usually safer.
          </Callout>
        )}
      </div>

      <div className="mt-4 min-h-6 text-sm" aria-live="polite">
        {updating && <span className="inline-flex items-center gap-2 text-muted"><Spinner /> Updating plan…</span>}
        {!updating && error && <span className="font-medium text-high">{error}</span>}
        {!updating && !error && changed && (
          <span className="text-muted">
            Your original plan: {inr(basePlan.cash_available)}
            {basePlan.overall_utilisation_after !== null && <>, overall usage ends at {pct(basePlan.overall_utilisation_after)}</>}.
          </span>
        )}
      </div>
      <p className="mt-1 text-xs text-muted">We describe risks in words only. Nobody outside the bureaus can say how many points a choice costs.</p>
    </section>
  )
}

function Toggle({ label, detail, checked, disabled, onChange }: {
  label: string; detail: string; checked: boolean; disabled?: boolean; onChange: (v: boolean) => void
}) {
  const id = useId()
  return (
    <div className={`flex items-center justify-between gap-4 rounded-xl border border-line px-4 py-3 ${disabled ? 'opacity-60' : ''}`}>
      <label htmlFor={id} className="min-w-0 flex-1 cursor-pointer">
        <span className="block font-medium">{label}</span>
        <span className="block text-sm text-muted">{detail}</span>
      </label>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-7 w-12 shrink-0 rounded-full transition-colors disabled:cursor-not-allowed ${checked ? 'bg-accent' : 'bg-ink/25'}`}
      >
        <span className={`absolute top-0.5 left-0.5 size-6 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-5' : ''}`} />
      </button>
    </div>
  )
}
