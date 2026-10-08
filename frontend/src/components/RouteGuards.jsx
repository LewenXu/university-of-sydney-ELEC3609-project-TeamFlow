import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import PageLoader from './PageLoader.jsx'


export function RequireAuth({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <PageLoader label="Checking your session" />
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />
  return children
}

export function RequireManager({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <PageLoader label="Opening manager workspace" />
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== 'MANAGER') return <Navigate to="/dashboard" replace />
  return children
}

export function RequireSupporter({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <PageLoader label="Opening your dashboard" />
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />
  if (user.role === 'MANAGER') return <Navigate to="/manager" replace />
  if (user.role !== 'USER') return <Navigate to="/control" replace />
  return children
}

export function RequireAdmin({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <PageLoader label="Opening control panel" />
  if (!user) return <Navigate to="/control/login" replace />
  if (user.role !== 'ADMIN' || !user.is_staff) return <Navigate to="/" replace />
  return children
}
