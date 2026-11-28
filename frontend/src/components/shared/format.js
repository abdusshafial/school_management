const timeZone = 'Asia/Dhaka'

export function dateLabel(value) {
  if (!value) return '—'
  const date = new Date(value.length === 10 ? value + 'T00:00:00+06:00' : value)
  return new Intl.DateTimeFormat('en-GB', { timeZone, dateStyle: 'medium' }).format(date)
}

export function dateTimeLabel(value) {
  return new Intl.DateTimeFormat('en-GB', { timeZone, dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

export function schoolDate() {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date())
  const get = field => parts.find(part => part.type === field).value
  return [get('year'), get('month'), get('day')].join('-')
}

export function schoolDateTimeValue(value) {
  if (!value) return ''
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(value))
  const get = field => parts.find(part => part.type === field).value
  return [get('year'), get('month'), get('day')].join('-') + 'T' + get('hour') + ':' + get('minute')
}

export function currency(value) {
  return new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT' }).format(value)
}
