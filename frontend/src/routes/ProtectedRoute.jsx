import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthProvider'
import { Feedback, Loading } from '../components/shared/Feedback'

export default function ProtectedRoute() {
  const auth = useAuth()
  const location = useLocation()
  if (auth.phase === 'loading') return <main className="standalone"><Loading label="Checking your session…" /></main>
  if (auth.phase === 'unavailable') return <main className="standalone"><Feedback message={auth.message} action={() => auth.restore()} /></main>
  if (auth.phase === 'anonymous') return <Navigate to="/login" replace state={{ from: location }} />
  return <Outlet />
}
