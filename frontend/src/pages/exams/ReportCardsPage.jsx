import { Link } from 'react-router-dom'
import RecordsPage from '../../components/shared/RecordsPage'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import GenerateReportForm from '../../features/exams/components/GenerateReportForm'
import { office, teachers } from '../../routes/navigation'
import { column } from '../fields'

const cards = {
  path: 'exams/report-cards/', title: 'Report cards',
  search: true, searchLabel: 'Search report cards', searchPlaceholder: 'Student name, ID or exam',
  columns: [
    column('student_name', 'Student', row => <Link className="data-link" to={String(row.id)}>{row.student_name}</Link>),
    column('exam_title', 'Exam'), column('section_label', 'Section'), column('gpa', 'GPA'),
    column('published_at', 'Status', row => <Status tone={row.published_at ? 'positive' : 'neutral'}>{row.published_at ? 'Published' : 'Draft'}</Status>),
  ],
}

function PublicationFilters({ value, change }) {
  return <div className="filters report-filters">
    <label>Publication<select value={value.status ?? ''} onChange={event => change({ ...value, status: event.target.value })}>
      <option value="">All reports</option>
      <option value="draft">Drafts</option>
      <option value="published">Published</option>
    </select></label>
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
