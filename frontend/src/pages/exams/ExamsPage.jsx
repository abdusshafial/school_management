import ModuleLayout from '../../components/shared/ModuleLayout'
import { dateTimeLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { office, teachers } from '../../routes/navigation'
import { column, enrollmentName, field, reference } from '../fields'

export default function ExamsPage() {
  return <ModuleLayout title="Exams" description="Review exam schedules, enter marks and publish results."
    tabs={[['schedule', 'Schedule'], ['results', 'Results']]} />
}

const number = { type: 'number', step: '0.01' }
export const examRecords = {
  schedule: {
    path: 'exams/schedule/', title: 'Exam schedule', singular: 'exam', write: office,
    columns: [
      column('title', 'Exam'), column('section_label', 'Section'), column('subject_name', 'Subject'),
      column('scheduled_at', 'Scheduled', row => dateTimeLabel(row.scheduled_at)),
      column('results_published', 'Results', row => <Status tone={row.results_published ? 'positive' : 'neutral'}>{row.results_published ? 'Published' : 'Unpublished'}</Status>),
    ],
    fields: [
      field('title', 'Exam title', { maxLength: 120 }),
      reference('section', 'Section', 'academic/sections/', { fixed: true }),
      reference('subject', 'Subject', 'academic/subjects/', { fixed: true, labelFor: row => row.name + ' · ' + row.class_label }),
      field('scheduled_at', 'Schedule', { type: 'datetime-local' }),
      field('max_marks', 'Maximum marks', { ...number, min: '0.01', fixed: true }),
      field('results_published', 'Publish results', { type: 'boolean' }),
    ],
  },
  results: {
    path: 'exams/results/', title: 'Exam results', singular: 'result', write: teachers,
    columns: [column('student_name', 'Student'), column('exam_title', 'Exam'), column('marks', 'Marks', row => row.status === 'absent' ? 'Absent' : row.marks + ' / ' + row.max_marks)],
    fields: [
      reference('exam', 'Exam', 'exams/schedule/', { fixed: true }),
      reference('enrollment', 'Enrollment', 'enrollments/', { labelFor: enrollmentName, fixed: true }),
      field('marks', 'Marks', { ...number, min: '0' }),
    ],
  },
}
