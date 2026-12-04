import assert from 'node:assert/strict'
import test from 'node:test'
import { currentGrade, previewAverages } from './gradePreview.js'

const marks = {
  mode: 'marks', max_marks: '100.00', pass_marks: '40.00',
  criteria: [{ label: 'Coursework', maximum: '20.00' }, { label: 'Exam', maximum: '80.00' }],
  bands: [
    { minimum: '80.00', letter: 'A', point: '5.00' },
    { minimum: '40.00', letter: 'C', point: '2.00' },
    { minimum: '0.00', letter: 'F', point: '0.00' },
  ],
}

test('compares the full score to thresholds', () => {
  const atThreshold = currentGrade({ marks: ['20', '60'] }, marks)
  assert.equal(atThreshold.grade, 'A')
  assert.equal(atThreshold.percent, '80.00')
  assert.equal(currentGrade({ marks: ['20', '59.99'] }, marks).grade, 'C')
  assert.equal(currentGrade({ marks: ['20', '19.99'] }, marks).point, 0)
})

test('distinguishes missing marks, out-of-range input and absence', () => {
  const incomplete = currentGrade({ marks: ['', '80.01'] }, marks)
  assert.deepEqual(incomplete.missing, ['Coursework'])
  assert.deepEqual(incomplete.invalid, [1])
  assert.equal(incomplete.point, undefined)
  assert.equal(currentGrade({ absent: true }, marks).point, 0)
})

test('gives a failing observation zero points', () => {
  const sheet = { mode: 'rating', criteria: [{ label: 'Developing', point: '3.00', passed: false }] }
  assert.deepEqual(currentGrade({ rating: 'Developing' }, sheet), {
    grade: 'Developing', point: 0, missing: [], invalid: [],
  })
})

test('rounds exact halfway values upward in GPA and CGPA', () => {
  const row = {
    other_points: '4.0100', other_weight: '1.00', other_count: 1,
    history_points: '4.0100', history_weight: '1.00',
  }
  assert.deepEqual(previewAverages(row, 4, '1.00'), {
    gpa: '4.01', cgpa: '4.01', paperCount: 2,
  })
  assert.equal(previewAverages(row, 0, '1.00').gpa, '2.01')
})
