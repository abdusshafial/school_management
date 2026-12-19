export const field = (key, label, settings = {}) => ({ key, label, ...settings })
export const reference = (key, label, from, settings = {}) => field(key, label, { from, type: 'reference', ...settings })
export const option = (value, label) => ({ value, label })
export const column = (key, label, render) => ({ key, label, render })
export const studentName = row => row.full_name + ' · ID ' + row.student_number
export const enrollmentName = row => [
  row.student_name, row.student_number && 'ID ' + row.student_number,
  row.section_label, row.roll_no != null && 'Roll ' + row.roll_no,
].filter(Boolean).join(' · ')
