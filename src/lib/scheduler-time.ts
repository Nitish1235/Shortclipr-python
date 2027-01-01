const DEFAULT_INTERVAL_MINUTES = 150
const SCHEDULER_TIME_ZONE = 'Asia/Kolkata'

export function parseSchedulerDate(value: unknown): Date | null {
  if (value == null || value === '') return null
  const raw = String(value).trim()
  if (!raw) return null
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw)
  const normalized = raw.includes('T') ? raw : raw.replace(' ', 'T')
  const date = new Date(hasZone ? normalized : `${normalized}Z`)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatSchedulerWhen(value: unknown): string {
  if (value == null || value === '') return 'Never'
  const date = parseSchedulerDate(value)
  if (!date) return String(value)
  return `${date.toLocaleString('en-IN', {
    timeZone: SCHEDULER_TIME_ZONE,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  })} IST`
}

export function nextFutureRun(
  nextRunAt: unknown,
  intervalMinutes: unknown,
  nowMs = Date.now(),
): string {
  const minutes = Number(intervalMinutes)
  const interval = Number.isFinite(minutes) && minutes > 0 ? minutes : DEFAULT_INTERVAL_MINUTES
  const stepMs = interval * 60 * 1000
  const start = parseSchedulerDate(nextRunAt)
  if (start && start.getTime() > nowMs) return start.toISOString()
  if (!start) return new Date(nowMs + stepMs).toISOString()
  const steps = Math.floor((nowMs - start.getTime()) / stepMs) + 1
  return new Date(start.getTime() + steps * stepMs).toISOString()
}
