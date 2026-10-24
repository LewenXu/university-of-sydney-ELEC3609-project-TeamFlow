import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import PageLoader from './PageLoader.jsx'
import LoadError from './LoadError.jsx'

function SessionGate({ children, label }) {
  const { loading, sessionError, refreshUser } = useAuth()
  if (loading) return <PageLoader label={label} />
  if (sessionError) return <LoadError message={sessionError} onRetry={refreshUser} />
  return children
}

export function RequireAuth({ children }) {
  const { user } = useAuth()
  const location = useLocation()
  return (
    <SessionGate label="Checking your session">
      {user ? children : <Navigate to="/login" state={{ from: location }} replace />}
    </SessionGate>
  )
}

export function RequireManager({ children }) {
  const { user } = useAuth()
  return (
    <SessionGate label="Opening manager workspace">
      {!user ? (
        <Navigate to="/login" replace />
      ) : user.role !== 'MANAGER' ? (
        <Navigate to="/dashboard" replace />
      ) : (
        children
      )}
    </SessionGate>
  )
}

export function RequireSupporter({ children }) {
  const { user } = useAuth()
  const location = useLocation()
  return (
    <SessionGate label="Opening your dashboard">
      {!user ? (
        <Navigate to="/login" state={{ from: location }} replace />
      ) : user.role === 'MANAGER' ? (
        <Navigate to="/manager" replace />
      ) : user.role !== 'USER' ? (
        <Navigate to="/control" replace />
      ) : (
        children
      )}
    </SessionGate>
  )
}

export function RequireAdmin({ children }) {
  const { user } = useAuth()
  return (
    <SessionGate label="Opening control panel">
      {!user ? (
        <Navigate to="/control/login" replace />
      ) : user.role !== 'ADMIN' || !user.is_staff ? (
        <Navigate to="/" replace />
      ) : (
        children
      )}
    </SessionGate>
  )
}
