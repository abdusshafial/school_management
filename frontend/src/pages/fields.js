export const field = (key, label, settings = {}) => ({ key, label, ...settings })
export const reference = (key, label, from, settings = {}) => field(key, label, { from, type: 'reference', ...settings })
export const option = (value, label) => ({ value, label })
export const column = (key, label, render) => ({ key, label, render })
export const enrollmentName = row => row.student_name + ' · ' + row.section_label
