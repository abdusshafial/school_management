export function matchesStudent(row, search) {
  const query = search.trim().toLowerCase()
  if (!query) return true
  const fields = [row.student_name, row.student_number, row.roll_no]
    .filter(value => value != null)
    .map(value => String(value).toLowerCase())
  return query.split(/\s+/).every(term => fields.some(value => value.includes(term)))
}
