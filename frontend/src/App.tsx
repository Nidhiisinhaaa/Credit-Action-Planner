import { useEffect, useState } from 'react'
import { fetchPlan, type Plan, type Profile } from './api'
import { emptyForm, flattenServerErrors, fromRequest, toRequest, validate, type FieldErrors, type FormState } from './form'
import { Diagnosis } from './screens/Diagnosis'
import { InputForm } from './screens/InputForm'
import { PlanView } from './screens/PlanView'
import { Start } from './screens/Start'
import { Footer } from './ui'

type Screen = 'start' | 'input' | 'diagnosis' | 'plan'

export default function App() {
  const [screen, setScreen] = useState<Screen>('start')
  const [form, setForm] = useState<FormState>(emptyForm)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [plan, setPlan] = useState<Plan | null>(null)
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
      const res = await fetchPlan(toRequest(next))
      if (!res.ok) {
        setErrors(flattenServerErrors(res.errors))
        setScreen('input')
        return false
      }
      setErrors({})
      setPlan(res.plan)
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
      <Header screen={screen} hasPlan={plan !== null} go={setScreen} onHome={restart} />
      <main id="main" className="pt-4">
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
        {screen === 'plan' && plan && (
          <PlanView plan={plan} onBack={() => setScreen('diagnosis')} onEdit={() => setScreen('input')} onRestart={restart} />
        )}
      </main>
      <Footer />
    </div>
  )
}

const steps: { id: Screen; label: string }[] = [
  { id: 'input', label: 'Details' },
  { id: 'diagnosis', label: 'Diagnosis' },
  { id: 'plan', label: 'Plan' },
]

function Header({ screen, hasPlan, go, onHome }: { screen: Screen; hasPlan: boolean; go: (s: Screen) => void; onHome: () => void }) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 py-4">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <button onClick={onHome} className="flex min-h-11 items-center gap-2 font-semibold" aria-label="Credit Action Planner, start over">
        <img src="/favicon.svg" alt="" className="size-7" />
        <span className="hidden sm:inline">Credit Action Planner</span>
      </button>
      {screen !== 'start' && (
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
    </header>
  )
}
