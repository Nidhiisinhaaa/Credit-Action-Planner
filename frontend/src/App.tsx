import { useEffect, useState, useSyncExternalStore } from 'react'
import { fetchPlan, isServerSlow, onServerSlowChange, type Plan, type PlanRequest, type Profile } from './api'
import { emptyForm, flattenServerErrors, fromRequest, toRequest, validate, type FieldErrors, type FormState } from './form'
import { inr } from './format'
import { Diagnosis } from './screens/Diagnosis'
import { InputForm } from './screens/InputForm'
import { PlanView } from './screens/PlanView'
import { Start } from './screens/Start'
import { Tracker } from './screens/Tracker'
import { loadSaved, newSaved, progress, toggleDone, writeSaved, type SavedPlan } from './tracking'
import { Button, Footer, Spinner } from './ui'
import type { Scenario } from './whatif'

type Screen = 'start' | 'input' | 'diagnosis' | 'plan' | 'tracker'

export default function App() {
  const [screen, setScreen] = useState<Screen>('start')
  const [form, setForm] = useState<FormState>(emptyForm)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [planRequest, setPlanRequest] = useState<PlanRequest | null>(null)
  const [planVersion, setPlanVersion] = useState(0)
  const [saved, setSaved] = useState<SavedPlan | null>(() => loadSaved())
  const [errors, setErrors] = useState<FieldErrors>({})
  const [submitting, setSubmitting] = useState(false)
  const [busyProfileId, setBusyProfileId] = useState<string | null>(null)
  const [networkError, setNetworkError] = useState<string | null>(null)

  useEffect(() => { window.scrollTo({ top: 0 }) }, [screen])

  /** Validate, call the backend engine, then show the diagnosis. Errors land on the form. */
  async function buildPlan(next: FormState): Promise<boolean> {
    setNetworkError(null)
    const local = validate(next)
    if (Object.keys(local).length) {
      setErrors(local)
      setScreen('input')
      return false
    }
    try {
      const request = toRequest(next)
      const res = await fetchPlan(request)
      if (!res.ok) {
        setErrors(flattenServerErrors(res.errors))
        setScreen('input')
        return false
      }
      setErrors({})
      setPlan(res.plan)
      setPlanRequest(request)
      setPlanVersion((v) => v + 1) // fresh what-if state for a fresh plan
      setScreen('diagnosis')
      return true
    } catch (e) {
      setNetworkError((e as Error).message)
      setScreen('input')
      return false
    }
  }

  async function pickProfile(p: Profile) {
    const next = fromRequest(p.input)
    setProfile(p)
    setForm(next)
    setBusyProfileId(p.id)
    await buildPlan(next)
    setBusyProfileId(null)
  }

  async function submit() {
    setSubmitting(true)
    await buildPlan(form)
    setSubmitting(false)
  }

  function savePlan(p: Plan, scenario: Scenario): boolean {
    const next = newSaved(p, scenario)
    if (!writeSaved(next)) return false
    setSaved(next)
    return true
  }

  function toggleStep(rank: number) {
    if (!saved) return
    const next = toggleDone(saved, rank)
    writeSaved(next) // if storage fails, ticks still work for this visit
    setSaved(next)
  }

  function removeSaved() {
    writeSaved(null)
    setSaved(null)
  }

  function restart() {
    setScreen('start')
    setForm(emptyForm())
    setProfile(null)
    setPlan(null)
    setErrors({})
    setNetworkError(null)
  }

  return (
    <div className="mx-auto min-h-screen max-w-3xl px-4 sm:px-6">
      <Header screen={screen} hasPlan={plan !== null} hasSaved={saved !== null} go={setScreen} onHome={restart} />
      <main id="main" className="pt-4">
        {screen === 'start' && saved && <ContinueBanner saved={saved} onOpen={() => setScreen('tracker')} />}
        {screen === 'start' && (
          <Start
            busyProfileId={busyProfileId}
            onPickProfile={pickProfile}
            onOwnDetails={() => { setProfile(null); setForm(emptyForm()); setPlan(null); setErrors({}); setScreen('input') }}
          />
        )}
        {screen === 'input' && (
          <InputForm
            form={form}
            setForm={setForm}
            errors={errors}
            submitting={submitting}
            networkError={networkError}
            onSubmit={submit}
            onBack={() => setScreen(plan ? 'diagnosis' : 'start')}
            profileName={profile?.name}
          />
        )}
        {screen === 'diagnosis' && plan && (
          <Diagnosis plan={plan} profileNote={profile?.note || undefined} onNext={() => setScreen('plan')} onEdit={() => setScreen('input')} />
        )}
        {screen === 'plan' && plan && planRequest && (
          <PlanView
            key={planVersion}
            plan={plan}
            request={planRequest}
            saved={saved}
            onSave={savePlan}
            onOpenTracker={() => setScreen('tracker')}
            onBack={() => setScreen('diagnosis')}
            onEdit={() => setScreen('input')}
            onRestart={restart}
          />
        )}
        {screen === 'tracker' && (
          <Tracker
            saved={saved}
            onToggle={toggleStep}
            onRemove={removeSaved}
            onBackToPlan={plan ? () => setScreen('plan') : undefined}
            onStart={restart}
          />
        )}
      </main>
      <WakingUp />
      <Footer />
    </div>
  )
}

const steps: { id: Screen; label: string }[] = [
  { id: 'input', label: 'Details' },
  { id: 'diagnosis', label: 'Diagnosis' },
  { id: 'plan', label: 'Plan' },
]

function ContinueBanner({ saved, onOpen }: { saved: SavedPlan; onOpen: () => void }) {
  const p = progress(saved)
  return (
    <div className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-accent/30 bg-accent-soft px-5 py-4">
      <div>
        <p className="font-semibold">You have a saved plan for {inr(saved.plan.cash_available)}</p>
        <p className="tabular text-sm text-muted">{p.doneCount} of {p.total} steps done</p>
      </div>
      <Button onClick={onOpen}>Continue tracking</Button>
    </div>
  )
}

function Header({ screen, hasPlan, hasSaved, go, onHome }: {
  screen: Screen; hasPlan: boolean; hasSaved: boolean; go: (s: Screen) => void; onHome: () => void
}) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 py-4">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <button onClick={onHome} className="flex min-h-11 items-center gap-2 font-semibold" aria-label="Credit Action Planner, start over">
        <img src="/favicon.svg" alt="" className="size-7" />
        <span className="hidden sm:inline">Credit Action Planner</span>
      </button>
      <div className="flex items-center gap-2">
      {screen !== 'start' && screen !== 'tracker' && (
        <nav aria-label="Progress">
          <ol className="flex items-center gap-1 text-sm">
            {steps.map((s, i) => {
              const current = s.id === screen
              const reachable = s.id === 'input' || hasPlan
              return (
                <li key={s.id} className="flex items-center gap-1">
                  {i > 0 && <span aria-hidden className="text-line">—</span>}
                  <button
                    disabled={!reachable || current}
                    onClick={() => go(s.id)}
                    aria-current={current ? 'step' : undefined}
                    className={`min-h-11 rounded-lg px-2.5 font-medium ${current ? 'text-ink' : reachable ? 'text-accent hover:bg-accent-soft' : 'text-muted/60'}`}
                  >
                    {s.label}
                  </button>
                </li>
              )
            })}
          </ol>
        </nav>
      )}
      {hasSaved && screen !== 'tracker' && (
        <button onClick={() => go('tracker')} className="min-h-11 rounded-lg border border-line bg-surface px-3 text-sm font-semibold text-accent hover:border-accent">
          Tracker
        </button>
      )}
      </div>
    </header>
  )
}

/** Shown while any request is unusually slow: usually Render's free server waking up. */
function WakingUp() {
  const slow = useSyncExternalStore(onServerSlowChange, isServerSlow)
  return (
    <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex justify-center px-4">
      {slow && (
        <div className="flex max-w-md items-start gap-3 rounded-xl border border-accent/30 bg-surface px-4 py-3 text-sm shadow-lg">
          <Spinner />
          <p>
            <span className="font-semibold">Waking up the server…</span>{' '}
            <span className="text-muted">It sleeps when nobody is using it, so this first request can take up to a minute.</span>
          </p>
        </div>
      )}
    </div>
  )
}
