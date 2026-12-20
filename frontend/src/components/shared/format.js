const timeZone = 'Asia/Dhaka'

export function dateLabel(value) {
  if (!value) return '—'
  const dateOnly = typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
  const date = new Date(dateOnly ? value + 'T00:00:00Z' : value)
  if (dateOnly && date.getUTCDate() !== Number(value.slice(-2))) return '-'
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('en-GB', { timeZone, dateStyle: 'medium' }).format(date)
}

export function dateTimeLabel(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('en-GB', { timeZone, dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

export function schoolDate() {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date())
  const get = field => parts.find(part => part.type === field).value
  return [get('year'), get('month'), get('day')].join('-')
}

export function schoolDateTimeValue(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(date)
  const get = field => parts.find(part => part.type === field).value
  return [get('year'), get('month'), get('day')].join('-') + 'T' + get('hour') + ':' + get('minute')
}

export function currency(value) {
  if ((typeof value !== 'number' && typeof value !== 'string') ||
    String(value).trim() === '' || !Number.isFinite(Number(value))) return '—'
  return new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT' }).format(value)
}
