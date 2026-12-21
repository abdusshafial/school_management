export function matchesStudent(row, search) {
  const query = search.trim().toLowerCase()
  if (!query) return true
  return [row.student_name, row.student_number, row.roll_no].some(value =>
    value != null && String(value).toLowerCase().includes(query)
  )
}
