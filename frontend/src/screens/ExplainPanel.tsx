import { useEffect, useRef, useState } from 'react'
import { fetchExplanation, type Explanation, type Language, type Plan } from '../api'
import { dateLabel, inr } from '../format'
import { Button, Spinner } from '../ui'

const LABELS: Record<Language, string> = { en: 'English', hi: 'हिन्दी' }

/**
 * "Explain simply": the server sends only the finished plan to the LLM and gets back
 * words for each step. Amounts and dates shown here come from the plan, not the LLM.
 */
export function ExplainPanel({ plan }: { plan: Plan }) {
  const [language, setLanguage] = useState<Language>('en')
  const [result, setResult] = useState<Explanation | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const controller = useRef<AbortController | null>(null)

  // A different plan (e.g. from the what-if panel) makes an old explanation stale.
  useEffect(() => {
    controller.current?.abort()
    setResult(null)
    setError(null)
    setLoading(false)
  }, [plan])

  async function run(lang: Language) {
    controller.current?.abort()
    const c = new AbortController()
    controller.current = c
    setLanguage(lang)
    setLoading(true)
    setError(null)
    try {
      setResult(await fetchExplanation(plan, lang, c.signal))
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError((e as Error).message)
    } finally {
      if (controller.current === c) setLoading(false)
    }
  }

  if (plan.actions.length === 0) return null
  const byRank = new Map(plan.actions.map((a) => [a.rank, a]))

  return (
    <section aria-labelledby="explain-title" className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="explain-title" className="font-serif text-lg font-semibold">In simple words</h2>
          <p className="text-sm text-muted">A plain explanation of this plan, in English or Hindi.</p>
        </div>
        <div role="group" aria-label="Language" className="inline-flex rounded-xl border border-line p-1">
          {(['en', 'hi'] as Language[]).map((l) => (
            <button
              key={l}
              type="button"
              lang={l}
              aria-pressed={language === l}
              onClick={() => (result ? run(l) : setLanguage(l))}
              className={`min-h-9 rounded-lg px-3 text-sm font-semibold ${language === l ? 'bg-accent text-white' : 'text-ink hover:bg-accent-soft'}`}
            >
              {LABELS[l]}
            </button>
          ))}
        </div>
      </div>

      {!result && (
        <Button className="mt-4" onClick={() => run(language)} disabled={loading}>
          {loading ? <><Spinner /> Explaining…</> : language === 'hi' ? 'आसान भाषा में समझाएँ' : 'Explain simply'}
        </Button>
      )}

      <div aria-live="polite">
        {error && <p className="mt-3 text-sm font-medium text-high" role="alert">{error}</p>}
        {loading && result && <p className="mt-3 inline-flex items-center gap-2 text-sm text-muted"><Spinner /> Explaining…</p>}

        {result && (
          <div lang={result.language} className={`mt-4 space-y-4 ${loading ? 'opacity-60' : ''}`}>
            <p className="text-[15px]">{result.summary}</p>
            <ol className="space-y-3">
              {result.steps.map((s) => {
                const a = byRank.get(s.rank)
                if (!a) return null
                return (
                  <li key={s.rank} className="rounded-xl border border-line px-4 py-3">
                    <p className="tabular text-sm font-semibold">
                      <span className="text-muted">{s.rank}.</span> {a.title}
                    </p>
                    {(a.amount !== null || a.do_by_date) && (
                      <p lang="en" className="tabular mt-0.5 text-xs text-muted">
                        {a.amount !== null && inr(a.amount)}
                        {a.amount !== null && a.do_by_date && ' · '}
                        {a.do_by_date && `By ${dateLabel(a.do_by_date)}`}
                      </p>
                    )}
                    <p className="mt-1.5 text-[15px]">{s.text}</p>
                  </li>
                )
              })}
            </ol>
            <p className="text-xs text-muted">
              <span lang="en" className="font-semibold">
                {result.source === 'ai' ? 'Worded by AI from your finished plan.' : 'Standard explanation (AI not available).'}
              </span>{' '}
              {result.note}
            </p>
          </div>
        )}
      </div>
    </section>
  )
}
