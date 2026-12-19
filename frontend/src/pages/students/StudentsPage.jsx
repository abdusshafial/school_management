import ModuleLayout from '../../components/shared/ModuleLayout'
import { StudentLink } from '../../components/shared/RecordsPage'
import StudentFilters from '../../features/students/components/StudentFilters'
import { dateLabel, schoolDate } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { office } from '../../routes/navigation'
import { listStudents } from '../../services/api/students.api'
import { column, field, reference, studentName } from '../fields'

export default function StudentsPage() {
  return <ModuleLayout title="Students" description="Find student profiles and review enrollment history."
    tabs={[['directory', 'Directory'], ['enrollments', 'Enrollments']]} />
}

function validateStudent(values) {
  const errors = {}
  if (!values.student_number.trim()) errors.student_number = 'Enter a student ID.'
  if (!values.full_name.trim()) errors.full_name = 'Enter the student’s name.'
  if (values.date_of_birth && values.date_of_birth > schoolDate()) errors.date_of_birth = 'Use today or an earlier date.'
  return errors
}

const active = field('is_active', 'Active', { type: 'boolean', default: true })
const status = column('is_active', 'Status', row => <Status tone={row.is_active ? 'positive' : 'neutral'}>{row.is_active ? 'Active' : 'Inactive'}</Status>)

export const studentRecords = {
  directory: {
    path: 'students/', title: 'Student directory', singular: 'student', search: true, searchLabel: 'Search students', searchPlaceholder: 'Search by name or ID',
    write: office, list: listStudents, filters: StudentFilters, removable: true,
    validate: validateStudent, partialUpdate: true,
    columns: [column('student_number', 'Student ID'), column('full_name', 'Name', row => <StudentLink student={row} />),
      column('placement_class', 'Class', row => row.placement?.class_name ?? '—'),
      column('placement_section', 'Section', row => row.placement?.section_name ?? '—'),
      column('placement_roll', 'Roll', row => row.placement?.roll_no ?? '—'),
      column('placement_year', 'School year', row => row.placement?.year_name ?? '—'), status],
    fields: [
      field('student_number', 'Student ID', { maxLength: 30, trim: true }), field('full_name', 'Full name', { maxLength: 150, trim: true }),
      field('date_of_birth', 'Date of birth', { type: 'date', required: false, max: schoolDate }),
      reference('user', 'Student account', 'auth/directory/', { query: { role: 'student' }, required: false }),
      field('guardians', 'Guardian accounts', { type: 'multi', from: 'auth/directory/', query: { role: 'guardian' }, required: false }),
      active,
    ],
  },
  enrollments: {
    path: 'enrollments/', title: 'Enrollment records', singular: 'enrollment', write: office,
    search: true, searchPlaceholder: 'Student name or ID',
    columns: [
      column('student_name', 'Student', row => <>{row.student_name}<small className="row-caption">{row.student_number}</small></>),
      column('section_label', 'Section'), column('roll_no', 'Roll'),
      column('joined_on', 'Joined', row => dateLabel(row.joined_on)), status,
    ],
    fields: [
      reference('student', 'Student', 'students/', { fixed: true, labelFor: studentName }),
      reference('section', 'Section', 'academic/sections/', { fixed: true }),
      field('joined_on', 'Joined', { type: 'date', fixed: true }), active,
    ],
  },
}
