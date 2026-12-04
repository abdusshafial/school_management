import ModuleLayout from '../../components/shared/ModuleLayout'
import { dateTimeLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import { office, teachers } from '../../routes/navigation'
import { column, enrollmentName, field, reference } from '../fields'

export default function ExamsPage() {
  const { user } = useAuth()
  const tabs = [
    ['schedule', 'Schedule'],
    ...(office.includes(user.role) ? [['sessions', 'Exam sessions'], ['grading', 'Grading']] : []),
    ...(teachers.includes(user.role) ? [['marks', 'Grade submission']] : []),
    ['report-cards', 'Report cards', { end: false }], ['results', 'Subject results'],
  ]
  return <ModuleLayout title="Exams" description="Schedule exams, enter subject marks and publish report cards." tabs={tabs} />
}

const number = { type: 'number', step: '0.01' }
const gradingScale = reference('grading_scheme', 'Grading scale', 'exams/grading-scales/')
const gradeName = reference('class_level', 'Class', 'academic/classes/')
const yearName = reference('year', 'School year', 'academic/years/')

export const examRecords = {
  sessions: {
    path: 'exams/sessions/', title: 'Exam sessions', singular: 'exam session', write: office,
    columns: [column('title', 'Exam'), column('class_name', 'Class'), column('year_name', 'School year'), column('scheme_name', 'Grading scale')],
    fields: [field('title', 'Exam title', { maxLength: 120 }), yearName, gradeName, gradingScale],
  },
  schedule: {
    path: 'exams/schedule/', title: 'Exam papers', singular: 'exam paper', write: office,
    columns: [
      column('title', 'Paper'), column('session_title', 'Exam session'), column('section_label', 'Section'), column('subject_name', 'Subject'),
      column('scheduled_at', 'Scheduled', row => dateTimeLabel(row.scheduled_at)),
      column('results_published', 'Results', row => row.session ? 'Published through report cards' :
        <Status tone={row.results_published ? 'positive' : 'neutral'}>{row.results_published ? 'Published' : 'Unpublished'}</Status>),
    ],
    fields: [
      field('title', 'Paper title', { maxLength: 120 }),
      reference('session', 'Exam session', 'exams/sessions/', { fixed: true, required: false }),
      reference('section', 'Section', 'academic/sections/', { fixed: true }),
      reference('subject', 'Subject', 'academic/subjects/', { fixed: true, labelFor: row => row.name + ' · ' + row.class_label }),
      field('scheduled_at', 'Schedule', { type: 'datetime-local' }),
      field('max_marks', 'Maximum marks', { ...number, min: '0.01', fixed: true }),
      field('pass_marks', 'Pass marks', { ...number, default: '0', min: '0', fixed: true }),
      field('weight', 'GPA weight', { ...number, default: '1', min: '0.01', fixed: true }),
      field('results_published', 'Publish standalone results', {
        type: 'boolean', visibleIf: values => !values.session, visibleOnEdit: record => !record.session,
      }),
    ],
  },
  results: {
    path: 'exams/results/', title: 'Subject results', singular: 'result',
    columns: [column('student_name', 'Student'), column('exam_title', 'Paper'), column('marks', 'Result', row =>
      row.status === 'absent' ? 'Absent' : row.status === 'rated' ? row.observation.label : row.marks + ' / ' + row.max_marks)],
  },
}

export const gradingRecords = {
  scales: {
    path: 'exams/grading-scales/', title: 'Grading scales', singular: 'grading scale', write: office,
    columns: [column('label', 'Scale'), column('locked_at', 'Status', row => row.locked_at ? 'Locked' : 'Editable')],
    fields: [
      field('name', 'Scale name', { maxLength: 80 }),
      field('version', 'Version', { type: 'number', min: '1', step: '1', default: '1' }),
    ],
  },
  bands: {
    path: 'exams/grade-bands/', title: 'Grade bands', singular: 'grade band', write: office,
    columns: [
      column('scheme_name', 'Scale'), column('min_percent', 'Minimum percent'),
      column('letter', 'Letter grade'), column('point', 'Grade point'),
    ],
    fields: [
      reference('scheme', 'Grading scale', 'exams/grading-scales/', { fixed: true }),
      field('min_percent', 'Minimum percent', { ...number, min: '0', max: 100 }),
      field('letter', 'Letter grade', { maxLength: 4 }),
      field('point', 'Grade point', { ...number, min: '0' }),
    ],
  },
}
