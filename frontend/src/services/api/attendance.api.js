import { apiRequest, listAllRecords, listRecords } from './client'

export const listSections = signal => listAllRecords('academic/sections/', {}, signal)
export const listClasses = signal => listAllRecords('academic/classes/', {}, signal)
export const getAttendanceRegister = (section, date, signal) => listRecords(
  'attendance/records/register/', { section, date }, signal,
)
export const saveAttendance = body => apiRequest('attendance/records/bulk/', { method: 'POST', body })
