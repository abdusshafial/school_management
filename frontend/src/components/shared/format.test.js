import test from 'node:test'
import assert from 'node:assert/strict'
import { dateLabel, dateTimeLabel, schoolDateTimeValue } from './format.js'

test('missing or invalid dates have safe display and input values', () => {
  for (const value of [null, '', 'invalid-date']) {
    assert.equal(dateLabel(value), '—')
    assert.equal(dateTimeLabel(value), '—')
    assert.equal(schoolDateTimeValue(value), '')
  }
})

test('date-time inputs retain the school timezone', () => {
  assert.equal(schoolDateTimeValue('2026-12-18T20:05:00Z'), '2026-12-19T02:05')
})
