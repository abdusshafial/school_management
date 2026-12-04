import { Link } from 'react-router-dom'
import RecordsPage from '../../components/shared/RecordsPage'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import GenerateReportForm from '../../features/exams/components/GenerateReportForm'
import { office } from '../../routes/navigation'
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

export default function ReportCardsPage() {
  const { user } = useAuth()
  return <>
    {office.includes(user.role) && <GenerateReportForm />}
    <RecordsPage resource={cards} />
  </>
}
