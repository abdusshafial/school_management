import ModuleLayout from '../../components/shared/ModuleLayout'
import { StudentLink } from '../../components/shared/RecordsPage'
import { dateLabel } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { office } from '../../routes/navigation'
import { listStudents } from '../../services/api/students.api'
import { column, field, reference } from '../fields'

export default function StudentsPage() {
  return <ModuleLayout title="Students" description="Find student profiles and review enrollment history."
    tabs={[['directory', 'Directory'], ['enrollments', 'Enrollments']]} />
}

const active = field('is_active', 'Active', { type: 'boolean', default: true })
const status = column('is_active', 'Status', row => <Status tone={row.is_active ? 'positive' : 'neutral'}>{row.is_active ? 'Active' : 'Inactive'}</Status>)

export const studentRecords = {
  directory: {
    path: 'students/', title: 'Student directory', singular: 'student', search: true, write: office, list: listStudents,
    columns: [column('student_number', 'Student ID'), column('full_name', 'Name', row => <StudentLink student={row} />), status],
    fields: [
      field('student_number', 'Student ID', { maxLength: 30 }), field('full_name', 'Full name', { maxLength: 150 }),
      field('date_of_birth', 'Date of birth', { type: 'date', required: false }),
      reference('user', 'Student account', 'auth/directory/', { query: { role: 'student' }, required: false }),
      field('guardians', 'Guardian accounts', { type: 'multi', from: 'auth/directory/', query: { role: 'guardian' }, required: false }),
      active,
    ],
  },
  enrollments: {
    path: 'enrollments/', title: 'Enrollment records', singular: 'enrollment', write: office,
    columns: [column('student_name', 'Student'), column('section_label', 'Section'), column('joined_on', 'Joined', row => dateLabel(row.joined_on)), status],
    fields: [
      reference('student', 'Student', 'students/', { fixed: true }),
      reference('section', 'Section', 'academic/sections/', { fixed: true }),
      field('joined_on', 'Joined', { type: 'date', fixed: true }), active,
    ],
  },
}
