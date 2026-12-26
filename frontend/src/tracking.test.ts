import { describe, expect, it } from 'vitest'
import type { Action, Plan } from './api'
import { STORAGE_KEY, loadSaved, newSaved, progress, toggleDone, writeSaved } from './tracking'

function memoryStore() {
  const m = new Map<string, string>()
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
  }
}

const act = (rank: number, type: Action['type'], amount: string | null): Action => ({
  rank, type, title: `Step ${rank}`, amount, do_by_date: '2027-01-10', reason: '', impact: 'High',
  account: null, utilisation_before: null, utilisation_after: null,
})

const plan: Plan = {
  today: '2027-01-07', cash_available: '25000.00', allocated: '25000.00', unallocated: '0.00',
  shortfall: '0.00', overall_utilisation_before: '55.5', overall_utilisation_after: '40.4',
  actions: [act(1, 'pay_overdue', '4200.00'), act(2, 'pay_due', '4200.00'),
    act(3, 'reduce_utilisation', '16600.00'), act(4, 'pause_applications', null)],
  diagnosis: [], notes: [], impact_note: '',
}
const scenario = { cash: 25000, missEmi: false, newCard: false }

describe('tracking storage', () => {
  it('saves and loads a plan', () => {
    const s = memoryStore()
    const saved = newSaved(plan, scenario, new Date('2027-01-07T10:00:00Z'))
    expect(writeSaved(saved, s)).toBe(true)
    expect(loadSaved(s)).toEqual(saved)
  })

  it('ignores missing, corrupt or old-format data', () => {
    const s = memoryStore()
    expect(loadSaved(s)).toBeNull()
    s.setItem(STORAGE_KEY, '{not json')
    expect(loadSaved(s)).toBeNull()
    s.setItem(STORAGE_KEY, JSON.stringify({ version: 0, plan }))
    expect(loadSaved(s)).toBeNull()
  })

  it('survives a storage that throws', () => {
    const broken = {
      getItem: () => { throw new Error('blocked') },
      setItem: () => { throw new Error('quota') },
      removeItem: () => { throw new Error('blocked') },
    }
    expect(loadSaved(broken)).toBeNull()
    expect(writeSaved(newSaved(plan, scenario), broken)).toBe(false)
    expect(writeSaved(newSaved(plan, scenario), null)).toBe(false)
  })

  it('clears the saved plan', () => {
    const s = memoryStore()
    writeSaved(newSaved(plan, scenario), s)
    writeSaved(null, s)
    expect(loadSaved(s)).toBeNull()
  })
})

describe('ticking and progress', () => {
  it('toggles ticks on and off', () => {
    let saved = newSaved(plan, scenario)
    saved = toggleDone(toggleDone(saved, 3), 1)
    expect(saved.done).toEqual([1, 3])
    saved = toggleDone(saved, 3)
    expect(saved.done).toEqual([1])
  })

  it('counts steps and rupees paid', () => {
    const saved = toggleDone(toggleDone(newSaved(plan, scenario), 1), 4)
    expect(progress(saved)).toEqual({ doneCount: 2, total: 4, paid: 4200, toPay: 25000 })
  })

  it('a ticked saved plan is independent of later plans', () => {
    const s = memoryStore()
    writeSaved(toggleDone(newSaved(plan, scenario), 2), s)
    // A what-if result is a different object; nothing writes it unless the user saves it.
    const whatIf: Plan = { ...plan, cash_available: '40000.00' }
    expect(whatIf.cash_available).not.toBe(loadSaved(s)?.plan.cash_available)
    expect(loadSaved(s)?.done).toEqual([2])
  })
})
