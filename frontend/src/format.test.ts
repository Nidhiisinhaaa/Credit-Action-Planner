import { describe, expect, it } from 'vitest'
import { daysBetween, dateLabel, inr, pct, relativeDay } from './format'

describe('inr', () => {
  it('uses Indian grouping', () => {
    expect(inr('100000.00')).toBe('₹1,00,000')
    expect(inr('2500000')).toBe('₹25,00,000')
    expect(inr(20000)).toBe('₹20,000')
    expect(inr('999')).toBe('₹999')
  })
  it('shows paise only when present', () => {
    expect(inr('1234.50')).toBe('₹1,234.50')
  })
  it('handles empty values', () => {
    expect(inr(null)).toBe('—')
    expect(inr('')).toBe('—')
    expect(inr('abc')).toBe('—')
  })
})

describe('pct', () => {
  it('drops a trailing .0', () => {
    expect(pct('90.0')).toBe('90%')
    expect(pct('61.8')).toBe('61.8%')
    expect(pct(null)).toBe('—')
  })
})

describe('dates', () => {
  it('formats without timezone drift', () => {
    expect(dateLabel('2027-01-07')).toBe('Thu, 7 Jan')
  })
  it('counts days and words them', () => {
    expect(daysBetween('2027-01-05', '2027-01-18')).toBe(13)
    expect(relativeDay('2027-01-05', '2027-01-05')).toBe('today')
    expect(relativeDay('2027-01-05', '2027-01-06')).toBe('tomorrow')
    expect(relativeDay('2027-01-05', '2027-01-18')).toBe('in 13 days')
  })
})
