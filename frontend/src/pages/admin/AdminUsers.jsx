import UserDialog from '../../components/admin/UserDialog.jsx'
import { useCallback, useState } from 'react'
import { FiEdit2, FiEye, FiFilter, FiPlus, FiSearch, FiUserCheck, FiUserX } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const blankUser = {
  username: '',
  email: '',
  first_name: '',
  last_name: '',
  phone_number: '',
  avatar_color: '#2563eb',
  role: 'USER',
  is_active: true,
  password: '',
  password_confirm: '',
  legacy_manager_id: '',
}

export default function AdminUsers() {
  const [filters, setFilters] = useState({ q: '', role: '', status: '', page: 1 })
  const [draftQuery, setDraftQuery] = useState('')
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const [dialog, setDialog] = useState(null)
  const [form, setForm] = useState(blankUser)
  const [formError, setFormError] = useState('')

  const requestUsers = useCallback(
    async (signal) => {
      const { data } = await api.get('/admin/users/', { params: filters, signal })
      return data
    },
    [filters],
  )
  const {
    data: payload,
    error,
    refreshError,
    loading,
    retry,
    refresh,
  } = useApiResource(requestUsers, 'The account directory could not be loaded.')
  const actionsDisabled = busy || loading || Boolean(refreshError)

  const closeDialog = () => {
    if (!busy) {
      setDialog(null)
      setFormError('')
    }
  }
  const openCreate = () => {
    setForm(blankUser)
    setFormError('')
    setDialog({ mode: 'create' })
  }
  const openUser = async (user, mode) => {
    setBusy(true)
    setNotice(null)
    try {
      const { data } = await api.get(`/admin/users/${user.id}/`)
      setForm(data)
      setFormError('')
      setDialog({ mode, user: data })
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'The account could not be opened.') })
    } finally {
      setBusy(false)
    }
  }
  const toggle = async (user) => {
    if (
      user.is_active &&
      !window.confirm(
        `Deactivate ${user.display_name}? They will be unable to sign in. Their account and data will be retained.`,
      )
    )
      return
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.patch(`/admin/users/${user.id}/`, { is_active: !user.is_active })
      setNotice({
        type: 'success',
        text: `${user.display_name} ${user.is_active ? 'deactivated' : 'reactivated'}.`,
      })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const save = async (event) => {
    event.preventDefault()
    if (actionsDisabled) return
    if (
      dialog.mode === 'edit' &&
      form.role !== dialog.user.role &&
      !window.confirm(
        `Switch this account to ${form.role === 'ADMIN' ? 'Administrator' : form.role === 'MANAGER' ? 'Manager' : 'Supporter'}? Existing sessions will be revoked. Any manager appointment will be removed when leaving the Manager role; the team and players are retained.`,
      )
    )
      return
    setBusy(true)
    setFormError('')
    setNotice(null)
    try {
      await ensureCsrf()
      if (dialog.mode === 'create') {
        const body = { ...form }
        if (form.role === 'MANAGER') body.legacy_manager_id = Number(form.legacy_manager_id)
        else delete body.legacy_manager_id
        await api.post('/admin/users/', body)
      } else {
        const { first_name, last_name, phone_number, avatar_color, role } = form
        const roleFields =
          role === 'MANAGER' && dialog.user.role !== 'MANAGER'
            ? { legacy_manager_id: Number(form.legacy_manager_id) }
            : {}
        await api.patch(`/admin/users/${dialog.user.id}/`, {
          first_name,
          last_name,
          phone_number,
          avatar_color,
          role,
          ...roleFields,
        })
      }
      setDialog(null)
      setNotice({
        type: 'success',
        text: dialog.mode === 'create' ? 'User account created.' : 'Account details saved.',
      })
      await refresh()
    } catch (err) {
      setFormError(errorMessage(err, 'The account could not be saved.'))
    } finally {
      setBusy(false)
    }
  }
  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value })

  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading account directory" />
  return (
    <div>
      <div className="admin-actions-row">
        <div className="admin-tabs">
          {[
            ['', 'All accounts'],
            ['USER', 'Supporters'],
            ['MANAGER', 'Managers'],
            ['ADMIN', 'Administrators'],
          ].map(([value, label]) => (
            <button
              key={value}
              className={filters.role === value ? 'active' : ''}
              aria-pressed={filters.role === value}
              onClick={() => setFilters({ ...filters, role: value, page: 1 })}
            >
              {label}
              {!value && <span>{payload.count}</span>}
            </button>
          ))}
        </div>
        <button className="button admin-primary" onClick={openCreate} disabled={actionsDisabled}>
          <FiPlus /> Create account
        </button>
      </div>
      {notice && (
        <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
          {notice.text}
        </InlineAlert>
      )}
      <RefreshError message={refreshError} onRetry={refresh} loading={loading} />
      <section className="admin-panel table-panel">
        <form
          className="admin-filterbar"
          onSubmit={(event) => {
            event.preventDefault()
            setFilters({ ...filters, q: draftQuery, page: 1 })
          }}
        >
          <label className="table-search">
            <FiSearch />
            <input
              aria-label="Search accounts"
              value={draftQuery}
              onChange={(event) => setDraftQuery(event.target.value)}
              placeholder="Name, username or email"
            />
          </label>
          <select
            aria-label="Filter account role"
            value={filters.role}
            onChange={(event) => setFilters({ ...filters, role: event.target.value, page: 1 })}
          >
            <option value="">All roles</option>
            <option value="USER">Supporter</option>
            <option value="MANAGER">Manager</option>
            <option value="ADMIN">Administrator</option>
          </select>
          <select
            aria-label="Filter account status"
            value={filters.status}
            onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}
          >
            <option value="">All account states</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
          </select>
          <button className="button admin-primary">
            <FiFilter /> Apply
          </button>
          <button
            type="button"
            className="button subtle"
            onClick={() => {
              setDraftQuery('')
              setFilters({ q: '', role: '', status: '', page: 1 })
            }}
          >
            Reset
          </button>
        </form>
        <div role="table" aria-label="Accounts" className="admin-table users-table">
          <div role="row" className="admin-tr admin-th">
            <span role="columnheader">Account</span>
            <span role="columnheader">Role</span>
            <span role="columnheader">Manager ID</span>
            <span role="columnheader">Joined</span>
            <span role="columnheader">Last login</span>
            <span role="columnheader">Status</span>
            <span role="columnheader">Control</span>
          </div>
          {payload.results.map((user) => (
            <div role="row" className="admin-tr" key={user.id}>
              <span role="cell" className="person-cell">
                <i className="avatar mini" style={{ '--avatar': user.avatar_color }}>
                  {user.display_name.slice(0, 2).toUpperCase()}
                </i>
                <span>
                  <b>{user.display_name}</b>
                  <small>{user.email}</small>
                </span>
              </span>
              <span role="cell">
                <i className={`role-pill ${user.role.toLowerCase()}`}>
                  {user.role === 'USER' ? 'supporter' : user.role.toLowerCase()}
                </i>
              </span>
              <span role="cell">{user.legacy_manager_id ? `#${user.legacy_manager_id}` : '—'}</span>
              <span role="cell">{new Date(user.date_joined).toLocaleDateString('en-AU')}</span>
              <span role="cell">
                {user.last_login ? new Date(user.last_login).toLocaleDateString('en-AU') : 'Never'}
              </span>
              <span role="cell">
                <i className={`status-pill ${user.is_active ? 'active' : 'inactive'}`}>
                  {user.is_active ? 'active' : 'inactive'}
                </i>
              </span>
              <span role="cell" className="account-controls">
                <button
                  className="small-action"
                  aria-label={`View ${user.display_name}`}
                  onClick={() => openUser(user, 'view')}
                  disabled={actionsDisabled}
                >
                  <FiEye /> View
                </button>
                <button
                  className="small-action"
                  aria-label={`Edit ${user.display_name}`}
                  onClick={() => openUser(user, 'edit')}
                  disabled={actionsDisabled}
                >
                  <FiEdit2 /> Edit
                </button>
                {user.role !== 'ADMIN' && (
                  <>
                    <button
                      className={user.is_active ? 'small-action danger' : 'small-action'}
                      onClick={() => toggle(user)}
                      disabled={actionsDisabled}
                    >
                      {user.is_active ? (
                        <>
                          <FiUserX /> Disable
                        </>
                      ) : (
                        <>
                          <FiUserCheck /> Enable
                        </>
                      )}
                    </button>
                  </>
                )}
              </span>
            </div>
          ))}
        </div>
        <Pagination
          page={payload.page}
          totalPages={payload.total_pages}
          count={payload.count}
          onChange={(page) => setFilters({ ...filters, page })}
        />
      </section>
      {dialog && (
        <UserDialog
          dialog={dialog}
          form={form}
          formError={formError}
          busy={busy}
          actionsDisabled={actionsDisabled}
          onClose={closeDialog}
          onSubmit={save}
          onChange={update}
          onEdit={() => setDialog({ ...dialog, mode: 'edit' })}
          onRoleChange={(role) =>
            setForm({
              ...form,
              role,
              legacy_manager_id:
                role === 'MANAGER' && dialog.user?.role === 'MANAGER'
                  ? dialog.user.legacy_manager_id
                  : '',
            })
          }
        />
      )}
    </div>
  )
}
