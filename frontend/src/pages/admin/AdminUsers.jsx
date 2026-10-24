import { useCallback, useState } from 'react'
import { FiEdit2, FiEye, FiFilter, FiPlus, FiSave, FiSearch, FiUserCheck, FiUserX, FiX } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import AccessibleModal from '../../components/AccessibleModal.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const blankUser = {
  username: '', email: '', first_name: '', last_name: '', phone_number: '',
  avatar_color: '#2563eb', role: 'USER', is_active: true,
  password: '', password_confirm: '', legacy_manager_id: '',
}

export default function AdminUsers() {
  const [filters, setFilters] = useState({ q: '', role: '', status: '', page: 1 })
  const [draftQuery, setDraftQuery] = useState('')
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const [dialog, setDialog] = useState(null)
  const [form, setForm] = useState(blankUser)
  const [formError, setFormError] = useState('')

  const requestUsers = useCallback(async (signal) => {
    const { data } = await api.get('/admin/users/', { params: filters, signal })
    return data
  }, [filters])
  const { data: payload, error, refreshError, loading, retry, refresh } = useApiResource(requestUsers, 'The account directory could not be loaded.')
  const actionsDisabled = busy || loading || Boolean(refreshError)

  const closeDialog = () => { if (!busy) { setDialog(null); setFormError('') } }
  const openCreate = () => { setForm(blankUser); setFormError(''); setDialog({ mode: 'create' }) }
  const openUser = async (user, mode) => {
    setBusy(true); setNotice(null)
    try {
      const { data } = await api.get(`/admin/users/${user.id}/`)
      setForm(data); setFormError(''); setDialog({ mode, user: data })
    } catch (err) { setNotice({ type: 'error', text: errorMessage(err, 'The account could not be opened.') }) }
    finally { setBusy(false) }
  }
  const toggle = async (user) => {
    if (user.is_active && !window.confirm(`Deactivate ${user.display_name}? They will be unable to sign in. Their account and data will be retained.`)) return
    setBusy(true); setNotice(null)
    try {
      await ensureCsrf()
      await api.patch(`/admin/users/${user.id}/`, { is_active: !user.is_active })
      setNotice({ type: 'success', text: `${user.display_name} ${user.is_active ? 'deactivated' : 'reactivated'}.` })
      await refresh()
    } catch (err) { setNotice({ type: 'error', text: errorMessage(err) }) }
    finally { setBusy(false) }
  }
  const save = async (event) => {
    event.preventDefault(); setBusy(true); setFormError(''); setNotice(null)
    try {
      await ensureCsrf()
      if (dialog.mode === 'create') {
        const body = { ...form }
        if (form.role === 'MANAGER') body.legacy_manager_id = Number(form.legacy_manager_id)
        else delete body.legacy_manager_id
        await api.post('/admin/users/', body)
      } else {
        const { first_name, last_name, phone_number, avatar_color } = form
        await api.patch(`/admin/users/${dialog.user.id}/`, { first_name, last_name, phone_number, avatar_color })
      }
      setDialog(null)
      setNotice({ type: 'success', text: dialog.mode === 'create' ? 'User account created.' : 'Account details saved.' })
      await refresh()
    } catch (err) { setFormError(errorMessage(err, 'The account could not be saved.')) }
    finally { setBusy(false) }
  }
  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value })
  const title = dialog?.mode === 'create' ? 'Create account' : dialog?.mode === 'view' ? 'Account details' : 'Edit account'

  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading account directory" />
  return (
    <div>
      <div className="admin-actions-row">
        <div className="admin-tabs">{[['', 'All accounts'], ['USER', 'Supporters'], ['MANAGER', 'Managers']].map(([value, label]) => <button key={value} className={filters.role === value ? 'active' : ''} aria-pressed={filters.role === value} onClick={() => setFilters({ ...filters, role: value, page: 1 })}>{label}{!value && <span>{payload.count}</span>}</button>)}</div>
        <button className="button admin-primary" onClick={openCreate} disabled={actionsDisabled}><FiPlus /> Create account</button>
      </div>
      {notice && <InlineAlert type={notice.type} onClose={() => setNotice(null)}>{notice.text}</InlineAlert>}
      <RefreshError message={refreshError} onRetry={refresh} loading={loading} />
      <section className="admin-panel table-panel">
        <form className="admin-filterbar" onSubmit={(event) => { event.preventDefault(); setFilters({ ...filters, q: draftQuery, page: 1 }) }}>
          <label className="table-search"><FiSearch /><input aria-label="Search accounts" value={draftQuery} onChange={(event) => setDraftQuery(event.target.value)} placeholder="Name, username or email" /></label>
          <select aria-label="Filter account role" value={filters.role} onChange={(event) => setFilters({ ...filters, role: event.target.value, page: 1 })}><option value="">Supporters and managers</option><option value="USER">Supporter</option><option value="MANAGER">Manager</option></select>
          <select aria-label="Filter account status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}><option value="">All account states</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option></select>
          <button className="button admin-primary"><FiFilter /> Apply</button><button type="button" className="button subtle" onClick={() => { setDraftQuery(''); setFilters({ q: '', role: '', status: '', page: 1 }) }}>Reset</button>
        </form>
        <div className="admin-table users-table">
          <div className="admin-tr admin-th"><span>Account</span><span>Role</span><span>Manager ID</span><span>Joined</span><span>Last login</span><span>Status</span><span>Control</span></div>
          {payload.results.map((user) => <div className="admin-tr" key={user.id}>
            <span className="person-cell"><i className="avatar mini" style={{ '--avatar': user.avatar_color }}>{user.display_name.slice(0, 2).toUpperCase()}</i><span><b>{user.display_name}</b><small>{user.email}</small></span></span>
            <span><i className={`role-pill ${user.role.toLowerCase()}`}>{user.role === 'USER' ? 'supporter' : user.role.toLowerCase()}</i></span><span>{user.legacy_manager_id ? `#${user.legacy_manager_id}` : '—'}</span>
            <span>{new Date(user.date_joined).toLocaleDateString('en-AU')}</span><span>{user.last_login ? new Date(user.last_login).toLocaleDateString('en-AU') : 'Never'}</span><span><i className={`status-pill ${user.is_active ? 'active' : 'inactive'}`}>{user.is_active ? 'active' : 'inactive'}</i></span>
            <span className="account-controls"><button className="small-action" aria-label={`View ${user.display_name}`} onClick={() => openUser(user, 'view')} disabled={actionsDisabled}><FiEye /> View</button>{user.role !== 'ADMIN' && <><button className="small-action" aria-label={`Edit ${user.display_name}`} onClick={() => openUser(user, 'edit')} disabled={actionsDisabled}><FiEdit2 /> Edit</button><button className={user.is_active ? 'small-action danger' : 'small-action'} onClick={() => toggle(user)} disabled={actionsDisabled}>{user.is_active ? <><FiUserX /> Disable</> : <><FiUserCheck /> Enable</>}</button></>}</span>
          </div>)}
        </div>
        <Pagination page={payload.page} totalPages={payload.total_pages} count={payload.count} onChange={(page) => setFilters({ ...filters, page })} />
      </section>
      {dialog && <AccessibleModal labelledBy="account-dialog-title" onClose={closeDialog} onSubmit={dialog.mode === 'view' ? (event) => event.preventDefault() : save}>
        <button type="button" className="modal-close" aria-label="Close dialog" onClick={closeDialog} disabled={actionsDisabled}><FiX /></button><span className="eyebrow">ACCOUNT MANAGEMENT</span><h2 id="account-dialog-title">{title}</h2>
        {formError && <InlineAlert type="error">{formError}</InlineAlert>}
        {dialog.mode === 'view' ? <><dl className="account-details">{[['Username', form.username], ['Email', form.email], ['First name', form.first_name], ['Last name', form.last_name], ['Phone', form.phone_number || 'Not provided'], ['Avatar colour', form.avatar_color], ['Role', form.role === 'USER' ? 'Supporter' : form.role.toLowerCase()], ['Status', form.is_active ? 'Active' : 'Inactive']].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><div className="modal-actions"><button type="button" className="button subtle" onClick={closeDialog}>Close</button>{form.role !== 'ADMIN' && <button type="button" className="button admin-primary" onClick={() => setDialog({ ...dialog, mode: 'edit' })}><FiEdit2 /> Edit account</button>}</div></> : <>
          <p>{dialog.mode === 'create' ? 'Create a supporter or manager account.' : 'Update the account’s personal details.'}</p>
          <div className="form-grid">
            {dialog.mode === 'create' && <><label>Username<input name="username" required maxLength="150" value={form.username} onChange={update} autoComplete="off" /></label><label>Email<input name="email" required type="email" maxLength="254" value={form.email} onChange={update} /></label></>}
            <label>First name<input name="first_name" required={dialog.mode === 'create'} maxLength="150" value={form.first_name} onChange={update} /></label><label>Last name<input name="last_name" required={dialog.mode === 'create'} maxLength="150" value={form.last_name} onChange={update} /></label>
            <label>Phone<input name="phone_number" maxLength="24" value={form.phone_number || ''} onChange={update} /></label><label>Avatar colour<div className="color-field"><input name="avatar_color" type="color" required value={form.avatar_color} onChange={update} /><span>{form.avatar_color}</span></div></label>
            {dialog.mode === 'create' && <><label>Role<select name="role" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value, legacy_manager_id: '' })}><option value="USER">Supporter</option><option value="MANAGER">Manager</option></select></label>{form.role === 'MANAGER' && <label>Legacy manager ID<input name="legacy_manager_id" required type="number" step="1" min="1" value={form.legacy_manager_id} onChange={update} /></label>}<label>Password<input name="password" required minLength="8" type="password" autoComplete="new-password" value={form.password} onChange={update} /></label><label>Confirm password<input name="password_confirm" required minLength="8" type="password" autoComplete="new-password" value={form.password_confirm} onChange={update} /></label></>}
          </div><div className="modal-actions"><button type="button" className="button subtle" onClick={closeDialog} disabled={actionsDisabled}>Cancel</button><button className="button admin-primary" disabled={actionsDisabled}><FiSave /> {busy ? 'Saving…' : dialog.mode === 'create' ? 'Create account' : 'Save changes'}</button></div>
        </>}
      </AccessibleModal>}
    </div>
  )
}
