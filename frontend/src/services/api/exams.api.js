import { apiRequest, listAllRecords, listRecords } from './client'

export const listExamPapers = signal => listAllRecords('exams/schedule/', {}, signal)
export const listExamSessions = signal => listAllRecords('exams/sessions/', {}, signal)
export const listExamSections = (session, signal) => listAllRecords('academic/sections/', {
  class_id: session.class_level, year_id: session.year,
}, signal)
export const listExamEnrollments = (section, signal) => listAllRecords('enrollments/', { section }, signal)
const gradeSheet = paper => 'exams/grade-sheets/' + paper + '/'
export const getGradeSheet = (paper, signal) => apiRequest(gradeSheet(paper), { signal })
export const configureGradeSheet = (paper, body) => apiRequest(gradeSheet(paper), { method: 'PUT', body })
export const saveGradeDraft = (paper, body) => apiRequest(gradeSheet(paper) + 'draft/', { method: 'PUT', body })
export const transitionGradeSheet = (paper, body) => apiRequest(gradeSheet(paper) + 'transition/', { method: 'POST', body })

export const getMarksSheet = (paper, signal) => listRecords('exams/results/sheet/', { paper }, signal)
export const saveMarksSheet = body => apiRequest('exams/results/sheet/', { method: 'POST', body })
export const calculateReportCard = (session, body) => apiRequest('exams/sessions/' + session + '/result/', { method: 'POST', body })
export const getReportCard = (id, signal) => apiRequest('exams/report-cards/' + id + '/', { signal })
