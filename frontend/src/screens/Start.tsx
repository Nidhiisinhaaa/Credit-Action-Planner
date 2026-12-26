import { useEffect, useState } from 'react'
import { fetchProfiles, type Profile } from '../api'
import { inr } from '../format'
import { Button, Callout, Spinner } from '../ui'

interface Props {
  onPickProfile: (p: Profile) => void
  onOwnDetails: () => void
  busyProfileId: string | null
}

export function Start({ onPickProfile, onOwnDetails, busyProfileId }: Props) {
  const [profiles, setProfiles] = useState<Profile[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    setError(null)
    setProfiles(null)
    fetchProfiles()
      .then((p) => live && setProfiles(p))
      .catch((e: Error) => live && setError(e.message))
    return () => { live = false }
  }, [attempt])

  return (
    <div>
      <section className="pt-6 pb-10 sm:pt-12">
        <p className="text-sm font-semibold tracking-wide text-accent uppercase">Credit Action Planner</p>
        <h1 className="mt-3 max-w-2xl font-serif text-[2.1rem] leading-[1.15] font-semibold sm:text-5xl">
          Know exactly where this month's money should go.
        </h1>
        <p className="mt-4 max-w-xl text-lg text-muted">
          Tell us what you can pay. You get a ranked, dated plan in rupees for your cards and loans,
          with the reason behind every step.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Button onClick={onOwnDetails}>Enter my own details</Button>
        </div>
        <p className="mt-3 text-sm text-muted">No login. No PAN, Aadhaar or card numbers. Takes about two minutes.</p>
      </section>

      <section aria-labelledby="samples">
        <div className="mb-4 flex items-baseline justify-between">
          <h2 id="samples" className="font-serif text-xl font-semibold">Or try a sample borrower</h2>
        </div>

        {error && (
          <Callout tone="error" title="Couldn't load the samples">
            <p>{error}</p>
            <Button variant="secondary" className="mt-3" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>
          </Callout>
        )}

        {!error && !profiles && (
          <ul className="grid gap-4 sm:grid-cols-3" aria-busy="true" aria-label="Loading sample borrowers">
            {[0, 1, 2].map((i) => (
              <li key={i} className="h-52 animate-pulse rounded-2xl border border-line bg-surface" />
            ))}
          </ul>
        )}

        {profiles && profiles.length === 0 && (
          <p className="text-muted">No sample borrowers are available right now. You can still enter your own details.</p>
        )}

        {profiles && profiles.length > 0 && (
          <ul className="grid gap-4 sm:grid-cols-3">
            {profiles.map((p) => {
              const busy = busyProfileId === p.id
              return (
                <li key={p.id} className="flex flex-col rounded-2xl border border-line bg-surface p-5">
                  <h3 className="font-serif text-lg font-semibold">{p.name}</h3>
                  <p className="mt-1.5 flex-1 text-sm text-muted">{p.description}</p>
                  <dl className="tabular mt-4 grid grid-cols-3 gap-2 border-t border-line pt-3 text-sm">
                    <div><dt className="text-xs text-muted">Cash</dt><dd className="font-semibold">{inr(p.input.cash_available)}</dd></div>
                    <div><dt className="text-xs text-muted">Cards</dt><dd className="font-semibold">{p.input.cards.length}</dd></div>
                    <div><dt className="text-xs text-muted">Loans</dt><dd className="font-semibold">{p.input.loans.length}</dd></div>
                  </dl>
                  <Button
                    variant="secondary"
                    className="mt-4 w-full"
                    disabled={busyProfileId !== null}
                    onClick={() => onPickProfile(p)}
                    aria-label={`Use the ${p.name} sample`}
                  >
                    {busy ? <><Spinner label="Building plan" /> Building plan…</> : 'Use this sample'}
                  </Button>
                </li>
              )
            })}
          </ul>
        )}
      </section>
    </div>
  )
}
