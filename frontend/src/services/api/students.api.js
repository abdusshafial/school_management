import { apiRequest, listRecords } from './client'

export const listStudents = (query, signal) => listRecords('students/', query, signal)
export const getStudent = (id, signal) => apiRequest('students/' + id + '/', { signal })
export const getStudentFilterOptions = signal => apiRequest('students/filter-options/', { signal })
