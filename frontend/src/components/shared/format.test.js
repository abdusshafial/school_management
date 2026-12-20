import test from 'node:test'
import assert from 'node:assert/strict'
import { currency, dateLabel, dateTimeLabel, schoolDateTimeValue } from './format.js'

test('missing or invalid dates have safe display and input values', () => {
  for (const value of [null, '', 'invalid-date']) {
    assert.equal(dateLabel(value), '—')
    assert.equal(dateTimeLabel(value), '—')
    assert.equal(schoolDateTimeValue(value), '')
  }
})

test('calendar dates reject impossible days while retaining valid leap days', () => {
  assert.equal(dateLabel('2026-02-30'), '-')
  assert.equal(dateLabel('2025-02-29'), '-')
  assert.equal(dateLabel('2024-02-29'), '29 Feb 2024')
})

test('date-time inputs retain the school timezone', () => {
  assert.equal(schoolDateTimeValue('2026-12-18T20:05:00Z'), '2026-12-19T02:05')
})

test('currency distinguishes unavailable amounts from zero', () => {
  for (const value of [null, undefined, '', '  ', 'invalid', NaN, Infinity, false]) {
    assert.equal(currency(value), '—')
  }
  const bdt = new Intl.NumberFormat('en-BD', { style: 'currency', currency: 'BDT' })
  assert.equal(currency(0), bdt.format(0))
  assert.equal(currency('1234.50'), bdt.format(1234.50))
})
