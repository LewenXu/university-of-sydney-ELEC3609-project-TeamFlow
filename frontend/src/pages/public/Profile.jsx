import { useEffect, useState } from 'react'
import { FiArrowLeft, FiCheck, FiMail, FiPhone, FiSave, FiUser } from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import { useAuth } from '../../components/AuthContext.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'

export default function Profile() {
  const { user, updateUser } = useAuth()
  const [form, setForm] = useState(user)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => setForm(user), [user])

  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value })
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      const { data } = await api.patch('/auth/me/', {
        username: form.username,
        email: form.email,
        first_name: form.first_name,
        last_name: form.last_name,
        phone_number: form.phone_number,
        avatar_color: form.avatar_color,
      })
      updateUser(data)
      setNotice({ type: 'success', text: 'Profile changes saved.' })
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'Profile could not be saved.') })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="profile-page section-wrap narrow">
      <Link to="/dashboard" className="back-link">
        <FiArrowLeft /> Dashboard
      </Link>
      <div className="profile-heading">
        <div className="avatar xlarge" style={{ '--avatar': form.avatar_color }}>
          {form.display_name.slice(0, 2).toUpperCase()}
        </div>
        <div>
          <span className="eyebrow">ACCOUNT SETTINGS</span>
          <h1>Your profile</h1>
          <p>Keep the details attached to your TeamFlow identity current.</p>
        </div>
        <span className="role-badge">
          <FiCheck /> {form.role.toLowerCase()}
        </span>
      </div>
      {notice && <InlineAlert type={notice.type}>{notice.text}</InlineAlert>}
      <form className="profile-card" onSubmit={submit}>
        <div className="form-section-title">
          <h2>Personal information</h2>
          <p>Used to personalise your experience and identify privileged actions.</p>
        </div>
        <div className="form-grid">
          <label>
            First name
            <div className="field-with-icon">
              <FiUser />
              <input name="first_name" maxLength="150" value={form.first_name} onChange={update} />
            </div>
          </label>
          <label>
            Last name
            <div className="field-with-icon">
              <FiUser />
              <input name="last_name" maxLength="150" value={form.last_name} onChange={update} />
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
              />
            </div>
          </label>
          <label>
            Email
            <div className="field-with-icon">
              <FiMail />
              <input
                name="email"
                required
                type="email"
                maxLength="254"
                value={form.email}
                onChange={update}
              />
            </div>
          </label>
          <label>
            Phone
            <div className="field-with-icon">
              <FiPhone />
              <input
                name="phone_number"
                maxLength="24"
                value={form.phone_number || ''}
                onChange={update}
                placeholder="Optional"
              />
            </div>
          </label>
          <label>
            Profile colour
            <div className="color-field">
              <input name="avatar_color" type="color" value={form.avatar_color} onChange={update} />
              <span>{form.avatar_color}</span>
            </div>
          </label>
        </div>
        <div className="form-footer">
          <span>Member since {new Date(form.date_joined).toLocaleDateString('en-AU')}</span>
          <button className="button primary" disabled={busy}>
            <FiSave /> {busy ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      </form>
    </div>
  )
}
