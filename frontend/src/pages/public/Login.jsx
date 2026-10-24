import { useState } from 'react'
import { FiArrowRight, FiLock, FiMail, FiShield } from 'react-icons/fi'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { errorMessage } from '../../api/client.js'
import { useAuth } from '../../components/AuthContext.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'

export default function Login() {
  const { user, login } = useAuth()
  const [form, setForm] = useState({ identifier: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()

  if (user) return <Navigate to={user.role === 'MANAGER' ? '/manager' : '/dashboard'} replace />

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const current = await login(form.identifier, form.password)
      const requested = location.state?.from?.pathname
      navigate(requested || (current.role === 'MANAGER' ? '/manager' : '/dashboard'), {
        replace: true,
      })
    } catch (err) {
      setError(errorMessage(err, 'Sign in failed.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-visual">
        <div>
          <span className="hero-kicker">
            <i /> SECURE MEMBER ACCESS
          </span>
          <h1>
            Your club world,
            <br />
            <em>ready when you are.</em>
          </h1>
          <p>
            Follow teams, save favourites and access your role-specific workspace from one account.
          </p>
          <div className="auth-proof">
            <span>
              <FiShield />
            </span>
            <div>
              <strong>Role-aware security</strong>
              <p>Supporters and managers only see the tools authorised for them.</p>
            </div>
          </div>
        </div>
      </section>
      <section className="auth-form-wrap">
        <div className="auth-form-card">
          <span className="eyebrow">WELCOME BACK</span>
          <h2>Sign in to TeamFlow</h2>
          <p>Use your email, username or original manager ID.</p>
          {error && <InlineAlert type="error">{error}</InlineAlert>}
          <form onSubmit={submit}>
            <label>
              Email, username or manager ID
              <div className="field-with-icon">
                <FiMail />
                <input
                  required
                  value={form.identifier}
                  onChange={(event) => setForm({ ...form, identifier: event.target.value })}
                  placeholder="you@example.com or 12345"
                  autoComplete="username"
                />
              </div>
            </label>
            <label>
              Password
              <div className="field-with-icon">
                <FiLock />
                <input
                  required
                  type="password"
                  value={form.password}
                  onChange={(event) => setForm({ ...form, password: event.target.value })}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                />
              </div>
            </label>
            <button className="button primary full" disabled={busy}>
              {busy ? (
                'Signing in…'
              ) : (
                <>
                  Sign in securely <FiArrowRight />
                </>
              )}
            </button>
          </form>
          <div className="demo-credentials">
            <strong>Demo access</strong>
            <span>Supporter: fan@teamflow.demo / Fan@12345</span>
            <span>Manager: 12345 / Manager@123</span>
          </div>
          <p className="auth-switch">
            New to TeamFlow? <Link to="/register">Create an account</Link>
          </p>
          <Link className="admin-entry" to="/control/login">
            <FiShield /> Administrator sign-in
          </Link>
        </div>
      </section>
    </div>
  )
}
