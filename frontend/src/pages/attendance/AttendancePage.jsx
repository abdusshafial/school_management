import ModuleLayout from '../../components/shared/ModuleLayout'
import { dateLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { useAuth } from '../../context/AuthProvider'
import { teachers } from '../../routes/navigation'
import { attendanceOptions } from '../../features/attendance/statuses'
import { column } from '../fields'

const tones = { present: 'positive', absent: 'negative', late: 'warning' }
export const attendanceRecords = {
  path: 'attendance/records/', title: 'Attendance history',
  search: true, searchLabel: 'Search attendance by student', searchPlaceholder: 'Student name or ID',
  columns: [
    column('date', 'Date', row => dateLabel(row.date)), column('student_name', 'Student'),
    column('status', 'Status', row => <Status tone={tones[row.status]}>{attendanceOptions.find(item => item.value === row.status)?.label}</Status>),
  ],
}

export default function AttendancePage() {
  const { user } = useAuth()
  const canTake = teachers.includes(user.role)
  const tabs = canTake ? [['register', 'Take attendance'], ['history', 'Attendance history']] : null
  return <ModuleLayout title="Attendance" description={canTake ? 'Take attendance by section and date, and review records.' : 'Review attendance records.'} tabs={tabs} />
}
