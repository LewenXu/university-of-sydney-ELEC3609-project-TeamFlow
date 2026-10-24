import { useState } from 'react'
import { FiArrowRight, FiCheck, FiLock, FiMail, FiUser } from 'react-icons/fi'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { errorMessage } from '../../api/client.js'
import { useAuth } from '../../components/AuthContext.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'

export default function Register() {
  const { user, register } = useAuth()
  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    password: '',
    password_confirm: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  if (user) return <Navigate to="/dashboard" replace />

  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value })
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await register(form)
      navigate('/dashboard')
    } catch (err) {
      setError(errorMessage(err, 'Account could not be created.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page register-page">
      <section className="auth-visual">
        <div>
          <span className="hero-kicker">
            <i /> JOIN THE LEAGUE
          </span>
          <h1>
            Closer to every
            <br />
            <em>club you follow.</em>
          </h1>
          <p>A free supporter account gives you a personalised league dashboard and saved clubs.</p>
          <ul className="register-benefits">
            <li>
              <FiCheck /> Follow unlimited clubs
            </li>
            <li>
              <FiCheck /> Live active-lineup visibility
            </li>
            <li>
              <FiCheck /> One secure profile
            </li>
          </ul>
        </div>
      </section>
      <section className="auth-form-wrap">
        <div className="auth-form-card wide">
          <span className="eyebrow">CREATE ACCOUNT</span>
          <h2>Join TeamFlow</h2>
          <p>It takes less than a minute.</p>
          {error && <InlineAlert type="error">{error}</InlineAlert>}
          <form onSubmit={submit} className="register-form">
            <label>
              First name
              <div className="field-with-icon">
                <FiUser />
                <input
                  name="first_name"
                  required
                  maxLength="150"
                  value={form.first_name}
                  onChange={update}
                />
              </div>
            </label>
            <label>
              Last name
              <div className="field-with-icon">
                <FiUser />
                <input
                  name="last_name"
                  required
                  maxLength="150"
                  value={form.last_name}
                  onChange={update}
                />
              </div>
            </label>
            <label>
              Username
              <div className="field-with-icon">
                <FiUser />
                <input
                  name="username"
                  required
                  maxLength="150"
                  value={form.username}
                  onChange={update}
                  autoComplete="username"
                />
              </div>
            </label>
            <label>
              Email address
              <div className="field-with-icon">
                <FiMail />
                <input
                  name="email"
                  type="email"
                  required
                  value={form.email}
                  onChange={update}
                  autoComplete="email"
                />
              </div>
            </label>
            <label>
              Password
              <div className="field-with-icon">
                <FiLock />
                <input
                  name="password"
                  type="password"
                  minLength="8"
                  required
                  value={form.password}
                  onChange={update}
                  autoComplete="new-password"
                />
              </div>
            </label>
            <label>
              Confirm password
              <div className="field-with-icon">
                <FiLock />
                <input
                  name="password_confirm"
                  type="password"
                  minLength="8"
                  required
                  value={form.password_confirm}
                  onChange={update}
                  autoComplete="new-password"
                />
              </div>
            </label>
            <p className="form-span form-hint">
              Use at least 8 characters. Avoid common passwords, all numbers, and words similar to
              your name, username or email.
            </p>
            <button className="button primary full form-span" disabled={busy}>
              {busy ? (
                'Creating account…'
              ) : (
                <>
                  Create supporter account <FiArrowRight />
                </>
              )}
            </button>
          </form>
          <p className="legal-copy">
            By joining, you agree to responsible use of the TeamFlow community platform.
          </p>
          <p className="auth-switch">
            Already a member? <Link to="/login">Sign in</Link>
          </p>
        </div>
      </section>
    </div>
  )
}
