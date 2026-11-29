import { Bell, BookOpen, CalendarCheck, ClipboardList, FilePlus, GraduationCap, LayoutGrid, ReceiptText } from 'lucide-react'

export const office = ['admin', 'registrar']
export const teachers = [...office, 'teacher']
export const school = [...teachers, 'guardian', 'student']
export const finance = ['admin', 'accountant']
export const billing = [...finance, 'guardian', 'student']
export const roleLabels = { admin: 'Administrator', registrar: 'Registrar', teacher: 'Teacher', accountant: 'Accountant', guardian: 'Guardian', student: 'Student' }

export const accountRoleLabels = { ...roleLabels, superadmin: 'SuperAdmin', principal: 'Principal', parent: 'Parent' }

export const navigation = [
  { to: '/', label: 'Dashboard', icon: LayoutGrid },
  { to: '/academic', label: 'Academics', icon: BookOpen, roles: teachers },
  { to: '/admissions', label: 'Admissions', icon: FilePlus, roles: office },
  { to: '/students', label: 'Students', icon: GraduationCap, roles: school },
  { to: '/attendance', label: 'Attendance', icon: CalendarCheck, roles: school },
  { to: '/exams', label: 'Exams', icon: ClipboardList, roles: school },
  { to: '/fees', label: 'Fees', icon: ReceiptText, roles: billing },
  { to: '/communication', label: 'Notices', icon: Bell },
]
