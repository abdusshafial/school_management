import PageHeader from '../../components/shared/PageHeader'
import RecordsPage from '../../components/shared/RecordsPage'
import { dateLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import { office, roleLabels } from '../../routes/navigation'
import { column, field, option } from '../fields'

const audiences = { all: 'Everyone', ...roleLabels }
const resource = {
  path: 'communication/notices/', title: 'School notices', singular: 'notice', write: office, details: true,
  search: true, searchPlaceholder: 'Search notice title or text',
  columns: [
    column('title', 'Title'), column('audience', 'Audience', row => audiences[row.audience]),
    column('created_at', 'Created', row => dateLabel(row.created_at)),
    column('published', 'Status', row => <Status tone={row.published ? 'positive' : 'neutral'}>{row.published ? 'Published' : 'Draft'}</Status>),
  ],
  fields: [
    field('title', 'Title', { maxLength: 150 }),
    field('audience', 'Audience', { type: 'select', options: Object.entries(audiences).map(([code, label]) => option(code, label)), default: 'all' }),
    field('body', 'Notice', { type: 'textarea', maxLength: 10000 }),
    field('published', 'Publish notice', { type: 'boolean' }),
  ],
}

function NoticeFilters({ value, change }) {
  return <div className="filters form-grid">
    <label>Publication<select value={value.published ?? ''} onChange={event => change({ published: event.target.value })}>
      <option value="">All notices</option>
      <option value="true">Currently published</option>
      <option value="false">Drafts</option>
    </select></label>
  </div>
}

const staffResource = { ...resource, filters: NoticeFilters }

export default function NoticesPage() {
  const { user } = useAuth()
  return <><PageHeader title="Notices" description="Read announcements from the school." />
    <RecordsPage resource={office.includes(user.role) ? staffResource : resource} /></>
}
