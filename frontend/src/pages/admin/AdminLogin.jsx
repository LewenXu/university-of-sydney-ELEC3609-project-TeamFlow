import { useState } from 'react'
import { FiArrowRight, FiDatabase, FiLock, FiShield } from 'react-icons/fi'
import { Navigate, useNavigate } from 'react-router-dom'
import { errorMessage } from '../../api/client.js'
import { useAuth } from '../../components/AuthContext.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'

export default function AdminLogin() {
  const { user, login } = useAuth()
  const [form, setForm] = useState({ identifier: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  if (user?.role === 'ADMIN' && user.is_staff) return <Navigate to="/control" replace />

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(form.identifier, form.password, true)
      navigate('/control', { replace: true })
    } catch (err) {
      setError(errorMessage(err, 'Control-panel sign in failed.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="admin-login-page">
      <section className="admin-login-brand">
        <div className="admin-login-logo">
          <span className="brand-mark">
            <i />
            <i />
            <i />
          </span>
          <span>
            <strong>TeamFlow</strong>
            <small>CONTROL CENTRE</small>
          </span>
        </div>
        <div>
          <span className="hero-kicker">
            <i /> RESTRICTED OPERATIONS ENVIRONMENT
          </span>
          <h1>
            Control the league.
            <br />
            <em>Protect its integrity.</em>
          </h1>
          <p>Privileged tools for identity, roster, content and operational governance.</p>
        </div>
        <div className="security-stack">
          <span>
            <FiShield />
            <b>Role-isolated access</b>
            <small>Administrator session required</small>
          </span>
          <span>
            <FiDatabase />
            <b>Audited changes</b>
            <small>Every privileged action recorded</small>
          </span>
        </div>
        <small className="build-label">TEAMFLOW PLATFORM · BUILD 2.0.0</small>
      </section>
      <section className="admin-login-form">
        <form onSubmit={submit}>
          <span className="control-icon">
            <FiShield />
          </span>
          <span className="eyebrow">ADMINISTRATOR ACCESS</span>
          <h2>Sign in to Control Centre</h2>
          <p>This entrance is separate from member and manager access.</p>
          {error && <InlineAlert type="error">{error}</InlineAlert>}
          <label>
            Administrator email
            <input
              type="email"
              value={form.identifier}
              onChange={(event) => setForm({ ...form, identifier: event.target.value })}
              placeholder="admin@teamflow.demo"
              required
              autoComplete="username"
            />
          </label>
          <label>
            Password
            <div className="field-with-icon">
              <FiLock />
              <input
                type="password"
                value={form.password}
                onChange={(event) => setForm({ ...form, password: event.target.value })}
                required
                autoComplete="current-password"
              />
            </div>
          </label>
          <button className="button admin-primary full" disabled={busy}>
            {busy ? (
              'Verifying access…'
            ) : (
              <>
                Enter control centre <FiArrowRight />
              </>
            )}
          </button>
          <div className="admin-demo">
            <b>Demo administrator</b>
            <span>admin@teamflow.demo</span>
            <span>Admin@12345</span>
          </div>
          <a href="/">← Return to public platform</a>
        </form>
      </section>
    </div>
  )
}
