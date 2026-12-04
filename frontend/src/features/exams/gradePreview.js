const hundredths = value => Math.round(Number(value) * 100)

function halfUpRatio(numerator, denominator) {
  return Math.floor((2 * numerator + denominator) / (2 * denominator))
}

export function currentGrade(value, sheet) {
  if (value.absent) return { grade: 'Absent', point: 0, missing: [], invalid: [] }
  if (sheet.mode === 'rating') {
    const rating = sheet.criteria.find(item => item.label === value.rating)
    return rating ? { grade: rating.label, point: rating.passed ? Number(rating.point) : 0, missing: [], invalid: [] } :
      { missing: ['Observation rating'], invalid: [] }
  }
  const missing = []
  const invalid = []
  let total = 0
  sheet.criteria.forEach((item, index) => {
    const mark = value.marks[index]
    if (mark === '') missing.push(item.label)
    else if (!/^(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(mark) || Number(mark) > Number(item.maximum)) invalid.push(index)
    else total += hundredths(mark)
  })
  const maximum = hundredths(sheet.max_marks)
  const percent = halfUpRatio(total * 10000, maximum) / 100
  const metrics = { total: (total / 100).toFixed(2), percent: percent.toFixed(2), missing, invalid }
  if (invalid.length || missing.length || !sheet.bands.length) return metrics
  const band = sheet.bands.find(item => total * 10000 >= hundredths(item.minimum) * maximum)
  if (total < hundredths(sheet.pass_marks)) return { ...metrics, grade: 'F', point: 0 }
  return { ...metrics, grade: band.letter, point: Number(band.point) }
}

function average(weightedPoints, weight) {
  return weight ? (halfUpRatio(weightedPoints, weight) / 100).toFixed(2) : '—'
}

export function previewAverages(row, point, paperWeight) {
  const weight = point == null ? 0 : hundredths(paperWeight)
  const termWeight = hundredths(row.other_weight) + weight
  const termPoints = Math.round(Number(row.other_points) * 10000) + hundredths(point ?? 0) * weight
  const cumulativeWeight = termWeight + hundredths(row.history_weight)
  const cumulativePoints = termPoints + Math.round(Number(row.history_points) * 10000)

  return {
    gpa: average(termPoints, termWeight),
    cgpa: average(cumulativePoints, cumulativeWeight),
    paperCount: row.other_count + Number(weight > 0),
  }
}
