import {describe, expect, it} from 'vitest'
import {formatSchedulerWhen, nextFutureRun, parseSchedulerDate} from './scheduler-time'

describe('scheduler next run clock', () => {
  it('advances a past next_run_at to a future cadence time', () => {
    const now = Date.parse('2027-01-01T05:27:00Z') // 10:57 AM IST
    const stale = '2026-12-31T18:18:47Z' // 11:48:47 PM IST
    const next = nextFutureRun(stale, 150, now)
    expect(Date.parse(next)).toBeGreaterThan(now)
    expect(next).toBe('2027-01-01T06:48:47.000Z')
    expect(formatSchedulerWhen(next)).toContain('1/1/2027')
    expect(formatSchedulerWhen(next)).toMatch(/12:18:47\s*pm IST/i)
  })

  it('treats a timezone-less UTC timestamp as UTC, then shows Asia/Calcutta', () => {
    const parsed = parseSchedulerDate('2026-12-31T18:18:47')
    expect(parsed?.toISOString()).toBe('2026-12-31T18:18:47.000Z')
    expect(formatSchedulerWhen('2026-12-31T18:18:47')).toMatch(/31\/12\/2026/)
    expect(formatSchedulerWhen('2026-12-31T18:18:47')).toMatch(/11:48:47\s*pm IST/i)
  })

  it('keeps a future next run unchanged', () => {
    const now = Date.parse('2027-01-01T05:27:00Z')
    expect(nextFutureRun('2027-01-01T06:48:47.000Z', 150, now)).toBe('2027-01-01T06:48:47.000Z')
  })
})
