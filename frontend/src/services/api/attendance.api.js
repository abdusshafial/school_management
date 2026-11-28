import { apiRequest, listAllRecords } from './client'

export const listSections = signal => listAllRecords('academic/sections/', {}, signal)
export const listRoster = (section, signal) => listAllRecords('enrollments/', { section, active: true }, signal)
export const listAttendance = (section, date, signal) => listAllRecords('attendance/records/', { section, date }, signal)
export const saveAttendance = body => apiRequest('attendance/records/bulk/', { method: 'POST', body })
