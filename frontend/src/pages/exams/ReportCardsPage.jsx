import { Link } from 'react-router-dom'
import RecordsPage from '../../components/shared/RecordsPage'
import { Feedback } from '../../components/shared/Feedback'
import { useExamOptions } from '../../features/exams/useExamOptions'
import { listExamSessions } from '../../services/api/exams.api'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import GenerateReportForm from '../../features/exams/components/GenerateReportForm'
import { office, teachers } from '../../routes/navigation'
import { column } from '../fields'
import { dateTimeLabel } from '../../components/shared/format'

const cards = {
  path: 'exams/report-cards/', title: 'Report cards',
  search: true, searchLabel: 'Search report cards', searchPlaceholder: 'Student name, ID or exam',
  columns: [
    column('student_name', 'Student', row => <>
      <Link className="data-link" to={String(row.id)}>{row.student_name}</Link>
      {(row.student_number || row.roll_no != null) && <small className="row-caption">
        {row.student_number && 'ID ' + row.student_number}{row.student_number && row.roll_no != null ? ' · ' : ''}
        {row.roll_no != null && 'Roll ' + row.roll_no}
      </small>}
    </>),
    column('exam_title', 'Exam'), column('year_name', 'School year'), column('section_label', 'Section'),
    column('total_marks', 'Total marks', row => row.percentage == null ? '—' : row.total_marks),
    column('percentage', 'Percentage', row => row.percentage == null ? '—' : row.percentage + '%'),
    column('gpa', 'GPA'),
    column('passed', 'Outcome', row => <Status tone={row.passed ? 'positive' : 'negative'}>{row.passed ? 'Passed' : 'Failed'}</Status>),
    column('published_at', 'Status', row => <Status tone={row.published_at ? 'positive' : 'neutral'}>{row.published_at ? 'Published' : 'Draft'}</Status>),
    column('published_at', 'Published / calculated', row => dateTimeLabel(row.published_at ?? row.calculated_at)),
  ],
}

function PublicationFilters({ value, change }) {
  const { user } = useAuth()
  const canFilterSessions = office.includes(user.role)
  const sessions = useExamOptions(listExamSessions, canFilterSessions ? undefined : null)
  const sessionPlaceholder = sessions.error ? 'Sessions unavailable' : !sessions.rows ? 'Loading sessions…' :
    sessions.rows.length ? 'All sessions' : 'No sessions available'

  return <div className="filters report-filters">
    <label>Publication<select value={value.status ?? ''} onChange={event => change({ ...value, status: event.target.value })}>
      <option value="">All reports</option>
      <option value="draft">Drafts</option>
      <option value="published">Published</option>
    </select></label>
    {canFilterSessions && <label>Exam session<select value={value.session ?? ''} aria-busy={!sessions.rows && !sessions.error} disabled={!sessions.rows?.length}
      onChange={event => change({ ...value, session: event.target.value })}>
      <option value="">{sessionPlaceholder}</option>
      {sessions.rows?.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
    </select></label>}
    {sessions.error && <Feedback message={sessions.error} action={sessions.retry} />}
  </div>
}

const staffCards = { ...cards, filters: PublicationFilters }

export default function ReportCardsPage() {
  const { user } = useAuth()
  return <>
    {office.includes(user.role) && <GenerateReportForm />}
    <RecordsPage resource={teachers.includes(user.role) ? staffCards : cards} />
  </>
}
