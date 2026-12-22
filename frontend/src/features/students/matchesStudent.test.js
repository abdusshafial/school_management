import test from 'node:test'
import assert from 'node:assert/strict'
import { matchesStudent } from './matchesStudent.js'

const student = { student_name: 'Amina Rahman', student_number: 'ST-024', roll_no: 7 }

test('matches student search terms across available fields in any order', () => {
  for (const search of ['', '  ', 'amina', 'RAHMAN AMINA', 'amina ST-024', 'st-024  7']) {
    assert.equal(matchesStudent(student, search), true)
  }
  assert.equal(matchesStudent(student, 'amina unknown'), false)
  assert.equal(matchesStudent({ student_name: 'Amina' }, '7'), false)
})
