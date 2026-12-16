import ModuleLayout from '../../components/shared/ModuleLayout'
import { dateLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import { teachers } from '../../routes/navigation'
import { attendanceOptions } from '../../features/attendance/statuses'
import { column } from '../fields'

const tones = { present: 'positive', absent: 'negative', late: 'warning' }
function AttendanceHistoryFilters({ value, change, invalid }) {
  return <div className="filters report-filters">
    <label>Status<select value={value.status ?? ''} onChange={event => change({ ...value, status: event.target.value })}>
      <option value="">All statuses</option>
      {attendanceOptions.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
    </select></label>
    <label>From<input type="date" value={value.date_from ?? ''} max={value.date_to || undefined}
      onChange={event => change({ ...value, date_from: event.target.value })} /></label>
    <label>Through<input type="date" value={value.date_to ?? ''} min={value.date_from || undefined} aria-invalid={invalid || undefined}
      onChange={event => change({ ...value, date_to: event.target.value })} /></label>
  </div>
}

export const attendanceRecords = {
  filters: AttendanceHistoryFilters,
  validateFilters: ({ date_from, date_to }) => date_from && date_to && date_from > date_to
    ? 'Choose a through date on or after the start date.' : '',
  path: 'attendance/records/', title: 'Attendance history',
  search: true, searchLabel: 'Search attendance by student', searchPlaceholder: 'Student name or ID',
  columns: [
    column('date', 'Date', row => dateLabel(row.date)),
    column('student_name', 'Student', row => <>{row.student_name}<small className="row-caption">{row.student_number}</small></>),
    column('section_label', 'Section'),
    column('status', 'Status', row => <Status tone={tones[row.status]}>{attendanceOptions.find(item => item.value === row.status)?.label}</Status>),
  ],
}

export default function AttendancePage() {
  const { user } = useAuth()
  const canTake = teachers.includes(user.role)
  const tabs = canTake ? [['register', 'Take attendance'], ['history', 'Attendance history']] : null
  return <ModuleLayout title="Attendance" description={canTake ? 'Take attendance by section and date, and review records.' : 'Review attendance records.'} tabs={tabs} />
}
