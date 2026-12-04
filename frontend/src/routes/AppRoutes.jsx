import { Link, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { useAuth } from '../context/AuthProvider'
import AuthLayout from '../layouts/AuthLayout'
import DashboardLayout from '../layouts/DashboardLayout'
import LoginPage from '../pages/auth/LoginPage'
import DashboardPage from '../pages/dashboard/DashboardPage'
import AcademicPage, { academicRecords } from '../pages/academic/AcademicPage'
import AdmissionsPage, { admissionRecords } from '../pages/admissions/AdmissionsPage'
import StudentsPage, { studentRecords } from '../pages/students/StudentsPage'
import StudentDetailPage from '../pages/students/StudentDetailPage'
import AttendancePage, { attendanceRecords } from '../pages/attendance/AttendancePage'
import AttendanceSheet from '../features/attendance/components/AttendanceSheet'
import ExamsPage, { examRecords, gradingRecords } from '../pages/exams/ExamsPage'
import MarksSheet from '../features/exams/components/MarksSheet'
import ReportCardsPage from '../pages/exams/ReportCardsPage'
import ReportCardPage from '../pages/exams/ReportCardPage'
import FeesPage, { feeRecords } from '../pages/fees/FeesPage'
import NoticesPage from '../pages/communication/NoticesPage'
import RecordsPage from '../components/shared/RecordsPage'
import ProtectedRoute from './ProtectedRoute'
import { teachers, school, billing, office } from './navigation'

function RoleRoute({ roles }) {
  const { user } = useAuth()
  return roles.includes(user.role) ? <Outlet /> : <div className="panel empty">
    <h1>Access denied</h1><Link to="/" className="text-link">Back to dashboard</Link>
  </div>
}

function AttendanceHome() {
  const { user } = useAuth()
  return <Navigate to={teachers.includes(user.role) ? 'register' : 'history'} replace />
}

function resourceRoutes(resources) {
  return Object.entries(resources).map(([path, resource]) => <Route key={path} path={path} element={<RecordsPage resource={resource} />} />)
}

export default function AppRoutes() {
  return <Routes>
    <Route element={<AuthLayout />}><Route path="/login" element={<LoginPage />} /></Route>
    <Route element={<ProtectedRoute />}>
      <Route element={<DashboardLayout />}>
        <Route index element={<DashboardPage />} />
        <Route element={<RoleRoute roles={teachers} />}>
          <Route path="academic" element={<AcademicPage />}>
            <Route index element={<Navigate to="years" replace />} />
            {resourceRoutes(academicRecords)}
          </Route>
        </Route>
        <Route element={<RoleRoute roles={office} />}>
          <Route path="admissions" element={<AdmissionsPage />}>
            <Route index element={<Navigate to="setup" replace />} />
            {resourceRoutes(admissionRecords)}
          </Route>
        </Route>
        <Route element={<RoleRoute roles={school} />}>
          <Route path="students" element={<StudentsPage />}>
            <Route index element={<Navigate to="directory" replace />} />
            {resourceRoutes(studentRecords)}
          </Route>
          <Route path="students/:id" element={<StudentDetailPage />} />
          <Route path="attendance" element={<AttendancePage />}>
            <Route index element={<AttendanceHome />} />
            <Route element={<RoleRoute roles={teachers} />}><Route path="register" element={<AttendanceSheet />} /></Route>
            <Route path="history" element={<RecordsPage resource={attendanceRecords} />} />
          </Route>
          <Route path="exams" element={<ExamsPage />}>
            <Route index element={<Navigate to="schedule" replace />} />
            {resourceRoutes({ schedule: examRecords.schedule, results: examRecords.results })}
            <Route element={<RoleRoute roles={teachers} />}>
              <Route path="marks" element={<MarksSheet />} />
            </Route>
            <Route element={<RoleRoute roles={office} />}>
              <Route path="sessions" element={<RecordsPage resource={examRecords.sessions} />} />
              <Route path="grading" element={<>
                <RecordsPage resource={gradingRecords.scales} />
                <RecordsPage resource={gradingRecords.bands} />
              </>} />
            </Route>
            <Route path="report-cards" element={<ReportCardsPage />} />
            <Route path="report-cards/:id" element={<ReportCardPage />} />
          </Route>
        </Route>
        <Route element={<RoleRoute roles={billing} />}>
          <Route path="fees" element={<FeesPage />}>
            <Route index element={<Navigate to="invoices" replace />} />
            {resourceRoutes(feeRecords)}
          </Route>
        </Route>
        <Route path="communication" element={<NoticesPage />} />
        <Route path="*" element={<div className="panel empty"><h1>Page not found</h1><Link to="/" className="text-link">Back to dashboard</Link></div>} />
      </Route>
    </Route>
  </Routes>
}
