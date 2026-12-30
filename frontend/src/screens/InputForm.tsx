import { useEffect, useId, useRef } from 'react'
import { inr } from '../format'
import {
  blankCard, blankLoan, cleanMoney, moneyInput, type CardForm, type FieldErrors, type FormState, type LoanForm,
} from '../form'
import { Button, Callout, Field, Spinner } from '../ui'

interface Props {
  form: FormState
  setForm: (f: FormState) => void
  errors: FieldErrors
  submitting: boolean
  networkError: string | null
  onSubmit: () => void
  onBack: () => void
  profileName?: string
}

export function InputForm({ form, setForm, errors, submitting, networkError, onSubmit, onBack, profileName }: Props) {
  const summaryRef = useRef<HTMLDivElement>(null)
  const errorCount = Object.keys(errors).length

  useEffect(() => {
    if (errorCount) summaryRef.current?.focus()
  }, [errors, errorCount])

  const updateCard = (i: number, patch: Partial<CardForm>) =>
    setForm({ ...form, cards: form.cards.map((c, j) => (j === i ? { ...c, ...patch } : c)) })
  const updateLoan = (i: number, patch: Partial<LoanForm>) =>
    setForm({ ...form, loans: form.loans.map((l, j) => (j === i ? { ...l, ...patch } : l)) })

  const cashPreview = Number(cleanMoney(form.cash, ''))

  return (
    <form
      noValidate
      onSubmit={(e) => { e.preventDefault(); onSubmit() }}
      className="space-y-8 pb-28 sm:pb-0"
      aria-describedby="privacy-note"
    >
      <header>
        <h1 className="font-serif text-3xl font-semibold">Your cards and loans</h1>
        <p className="mt-2 text-muted">
          {profileName ? `Editing the "${profileName}" sample. ` : ''}
          Rough numbers from your latest statements are fine.
        </p>
      </header>

      {errorCount > 0 && (
        <div ref={summaryRef} tabIndex={-1} className="outline-none">
          <Callout tone="error" title={`Please fix ${errorCount === 1 ? '1 field' : `${errorCount} fields`} below`}>
            {errors.non_field_errors ?? 'Each field with a problem is marked in red.'}
          </Callout>
        </div>
      )}
      {networkError && <Callout tone="error" title="Couldn't build your plan">{networkError}</Callout>}

      <Section title="This month" description="Everything you can put toward cards and loans this month, including EMIs and minimum dues.">
        <Field
          id="cash_available" label="Cash available for credit payments" prefix="₹" inputMode="decimal"
          placeholder="25000" value={form.cash} error={errors.cash_available}
          hint={Number.isFinite(cashPreview) && form.cash ? inr(cashPreview) : undefined}
          onChange={(e) => setForm({ ...form, cash: moneyInput(e.target.value) })}
          className="max-w-sm"
        />
      </Section>

      <Section title="Credit cards" description="Balance is what you owe today. Limit is the card's total credit limit.">
        {form.cards.length === 0 && <Empty text="No cards added." />}
        <div className="space-y-4">
          {form.cards.map((c, i) => (
            <AccountPanel key={c.key} title={c.name || `Card ${i + 1}`} onRemove={() => setForm({ ...form, cards: form.cards.filter((_, j) => j !== i) })}>
              <Field id={`cards.${i}.name`} label="Name" placeholder="e.g. HDFC Millennia" value={c.name} error={errors[`cards.${i}.name`]} onChange={(e) => updateCard(i, { name: e.target.value })} className="sm:col-span-2" maxLength={40} />
              <Money id={`cards.${i}.limit`} label="Credit limit" value={c.limit} errors={errors} onChange={(v) => updateCard(i, { limit: v })} />
              <Money id={`cards.${i}.balance`} label="Balance owed" value={c.balance} errors={errors} onChange={(v) => updateCard(i, { balance: v })} />
              <Money id={`cards.${i}.minimum_due`} label="Minimum due (unpaid)" value={c.minimum_due} errors={errors} onChange={(v) => updateCard(i, { minimum_due: v })} hint="Don't include overdue here. Bank statements often add it to the minimum due. Leave blank if already paid." />
              <Money id={`cards.${i}.overdue_amount`} label="Overdue amount" value={c.overdue_amount} errors={errors} onChange={(v) => updateCard(i, { overdue_amount: v })} hint="Missed from earlier months." />
              {Number(cleanMoney(c.overdue_amount)) > 0 && (
                <DateField id={`cards.${i}.overdue_since`} label="Overdue since (optional)" value={c.overdue_since} errors={errors} onChange={(v) => updateCard(i, { overdue_since: v })} />
              )}
              <DateField id={`cards.${i}.statement_date`} label="Next statement date" value={c.statement_date} errors={errors} onChange={(v) => updateCard(i, { statement_date: v })} />
              <DateField id={`cards.${i}.due_date`} label="Payment due date" value={c.due_date} errors={errors} onChange={(v) => updateCard(i, { due_date: v })} />
              <Rate id={`cards.${i}.interest_rate`} value={c.interest_rate} errors={errors} onChange={(v) => updateCard(i, { interest_rate: v })} />
            </AccountPanel>
          ))}
        </div>
        <Button type="button" variant="ghost" className="mt-3" onClick={() => setForm({ ...form, cards: [...form.cards, blankCard()] })}>+ Add a card</Button>
      </Section>

      <Section title="Loans" description="Home, car, two-wheeler, personal or education loans with an EMI.">
        {form.loans.length === 0 && <Empty text="No loans added." />}
        <div className="space-y-4">
          {form.loans.map((l, i) => (
            <AccountPanel key={l.key} title={l.name || `Loan ${i + 1}`} onRemove={() => setForm({ ...form, loans: form.loans.filter((_, j) => j !== i) })}>
              <Field id={`loans.${i}.name`} label="Name" placeholder="e.g. Car loan" value={l.name} error={errors[`loans.${i}.name`]} onChange={(e) => updateLoan(i, { name: e.target.value })} className="sm:col-span-2" maxLength={40} />
              <Money id={`loans.${i}.emi`} label="This month's EMI" value={l.emi} errors={errors} onChange={(v) => updateLoan(i, { emi: v })} />
              <Money id={`loans.${i}.overdue_amount`} label="Overdue amount" value={l.overdue_amount} errors={errors} onChange={(v) => updateLoan(i, { overdue_amount: v })} hint="Missed EMIs from earlier months." />
              {Number(cleanMoney(l.overdue_amount)) > 0 && (
                <DateField id={`loans.${i}.overdue_since`} label="Overdue since (optional)" value={l.overdue_since} errors={errors} onChange={(v) => updateLoan(i, { overdue_since: v })} />
              )}
              <DateField id={`loans.${i}.due_date`} label="EMI due date" value={l.due_date} errors={errors} onChange={(v) => updateLoan(i, { due_date: v })} />
              <Rate id={`loans.${i}.interest_rate`} value={l.interest_rate} errors={errors} onChange={(v) => updateLoan(i, { interest_rate: v })} />
            </AccountPanel>
          ))}
        </div>
        <Button type="button" variant="ghost" className="mt-3" onClick={() => setForm({ ...form, loans: [...form.loans, blankLoan()] })}>+ Add a loan</Button>
      </Section>

      <Section title="Credit history" description="These don't need money, but they can still matter.">
        <Field
          id="applications_last_6_months" label="Loan or card applications in the last 6 months" inputMode="numeric"
          value={form.applications} error={errors.applications_last_6_months}
          onChange={(e) => setForm({ ...form, applications: e.target.value })} className="max-w-sm"
        />
        <fieldset className="mt-5">
          <legend className="text-sm font-medium">Anything on your credit report that looks wrong?</legend>
          <p className="text-xs text-muted">For example, a loan you closed still shown as active.</p>
          <div className="mt-2 space-y-2">
            {form.issues.map((issue, i) => (
              <div key={i} className="flex gap-2">
                <Field
                  id={`report_issues.${i}`} label={`Issue ${i + 1}`} value={issue} maxLength={200}
                  error={errors[`report_issues.${i}`]} className="flex-1 [&>label]:sr-only"
                  onChange={(e) => setForm({ ...form, issues: form.issues.map((s, j) => (j === i ? e.target.value : s)) })}
                />
                <Button type="button" variant="ghost" aria-label={`Remove issue ${i + 1}`} onClick={() => setForm({ ...form, issues: form.issues.filter((_, j) => j !== i) })}>Remove</Button>
              </div>
            ))}
          </div>
          {form.issues.length < 10 && (
            <Button type="button" variant="ghost" className="mt-2" onClick={() => setForm({ ...form, issues: [...form.issues, ''] })}>+ Add a possible error</Button>
          )}
        </fieldset>
      </Section>

      <p id="privacy-note" className="text-sm text-muted">
        We only need rough amounts and dates. We never ask for PAN, Aadhaar, card numbers or bank logins.
      </p>

      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-paper/95 px-4 py-3 backdrop-blur sm:static sm:border-0 sm:bg-transparent sm:p-0">
        <div className="mx-auto flex max-w-3xl gap-3">
          <Button type="button" variant="secondary" onClick={onBack}>Back</Button>
          <Button type="submit" className="flex-1 sm:flex-none" disabled={submitting}>
            {submitting ? <><Spinner /> Building your plan…</> : 'Build my plan'}
          </Button>
        </div>
      </div>
    </form>
  )
}

function Section({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <h2 className="font-serif text-xl font-semibold">{title}</h2>
      <p className="mt-1 mb-4 text-sm text-muted">{description}</p>
      {children}
    </section>
  )
}

function AccountPanel({ title, onRemove, children }: { title: string; onRemove: () => void; children: React.ReactNode }) {
  const headingId = useId()
  return (
    <div role="group" aria-labelledby={headingId} className="rounded-xl border border-line p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 id={headingId} className="font-semibold">{title}</h3>
        <button type="button" onClick={onRemove} className="min-h-11 rounded-lg px-3 text-sm font-medium text-muted hover:text-high" aria-label={`Remove ${title}`}>
          Remove
        </button>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">{children}</div>
    </div>
  )
}

function Empty({ text }: { text: string }) {
  return <p className="rounded-xl border border-dashed border-line px-4 py-5 text-center text-sm text-muted">{text}</p>
}

type Sub = { id: string; value: string; errors: FieldErrors; onChange: (v: string) => void }

function Money({ id, label, value, errors, onChange, hint }: Sub & { label: string; hint?: string }) {
  return <Field id={id} label={label} prefix="₹" inputMode="decimal" placeholder="0" value={value} error={errors[id]} hint={hint} onChange={(e) => onChange(moneyInput(e.target.value))} />
}

function DateField({ id, label, value, errors, onChange }: Sub & { label: string }) {
  return <Field id={id} label={label} type="date" value={value} error={errors[id]} onChange={(e) => onChange(e.target.value)} />
}

function Rate({ id, value, errors, onChange }: Sub) {
  return <Field id={id} label="Interest rate (% a year)" inputMode="decimal" placeholder="36" value={value} error={errors[id]} onChange={(e) => onChange(e.target.value)} />
}
