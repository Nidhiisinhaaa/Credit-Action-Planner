// Static render checks (no DOM library): the shortfall list, privacy note and footer wording.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { UnpaidItem } from '../api'
import { Footer } from '../ui'
import { PrivacyNote } from './ExplainPanel'
import { UnpaidList } from './PlanView'

const unpaid: UnpaidItem[] = [
  { account: 'ICICI Amazon Pay', account_type: 'card', kind: 'minimum due', amount_due: '2600.00', paid: '300.00', unpaid: '2300.00', due_date: '2027-01-25' },
  { account: 'SBI Card', account_type: 'card', kind: 'minimum due', amount_due: '1900.00', paid: '0.00', unpaid: '1900.00', due_date: '2027-01-28' },
  { account: 'HDFC Regalia', account_type: 'card', kind: 'overdue', amount_due: '4000.00', paid: '0.00', unpaid: '4000.00', due_date: '2027-01-05' },
]
const text = (html: string) => html.replace(/<[^>]+>/g, '').replace(/&quot;/g, '"').replace(/&#x27;/g, "'")

describe('UnpaidList', () => {
  it('lists each unpaid item with its amount and due date', () => {
    const t = text(renderToStaticMarkup(<UnpaidList items={unpaid} />))
    expect(t).toContain('₹2,300 minimum due on ICICI Amazon Pay (₹300 of ₹2,600 paid) · due Mon, 25 Jan')
    expect(t).toContain('₹1,900 minimum due on SBI Card · due Thu, 28 Jan')
    expect(t).toContain('₹4,000 overdue on HDFC Regalia · already late')
  })
})

describe('privacy wording', () => {
  it('says the plan goes to Groq, with labels instead of names', () => {
    const t = text(renderToStaticMarkup(<PrivacyNote />))
    expect(t).toContain('Groq, an outside AI service')
    expect(t).toContain('labels like "Card 1"')
  })
  it('footer matches', () => {
    const t = text(renderToStaticMarkup(<Footer />))
    expect(t).toContain('Educational tool, not financial advice')
    expect(t).toContain('Groq, an outside AI service')
    expect(t).toContain('labels like "Card 1"')
  })
})
