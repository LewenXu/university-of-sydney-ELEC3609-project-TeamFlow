import ManagerAssignmentDialog from '../../components/admin/ManagerAssignmentDialog.jsx'
import TeamForm from '../../components/admin/TeamForm.jsx'
import { useCallback, useState } from 'react'
import {
  FiEdit2,
  FiExternalLink,
  FiFilter,
  FiPlus,
  FiSearch,
  FiShield,
  FiTrash2,
} from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const blankTeam = {
  local_name: '',
  team_name: '',
  slug: '',
  description: '',
  accent_color: '#2563eb',
  status: 'ACTIVE',
  founded_year: '',
}
const statuses = ['ACTIVE', 'INACTIVE', 'ARCHIVED']

export default function AdminTeams() {
  const [filters, setFilters] = useState({ q: '', status: '', page: 1 })
  const [draftQuery, setDraftQuery] = useState('')
  const [dialog, setDialog] = useState(null)
  const [form, setForm] = useState(blankTeam)
  const [assignment, setAssignment] = useState(null)
  const [formError, setFormError] = useState('')
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  const requestTeams = useCallback(
    async (signal) => {
      const { data } = await api.get('/admin/teams/', { params: filters, signal })
      return data
    },
    [filters],
  )
  const requestManagers = useCallback(async (signal) => {
    const { data } = await api.get('/admin/managers/', { signal })
    return data
  }, [])
  const {
    data: payload,
    error,
    refreshError,
    loading,
    retry,
    refresh,
  } = useApiResource(requestTeams, 'Team administration data could not be loaded.')
  const {
    data: managers,
    error: managerError,
    refreshError: managerRefreshError,
    loading: managersLoading,
    retry: retryManagers,
    refresh: refreshManagers,
  } = useApiResource(requestManagers, 'Manager options could not be loaded.')
  const eligibleManagers = (managers || []).filter(
    (manager) => !manager.team && manager.user.is_active && manager.user.role === 'MANAGER',
  )
  const actionsDisabled =
    busy || loading || managersLoading || Boolean(refreshError || managerRefreshError)
  const refreshAppointments = () => Promise.all([refresh(), refreshManagers()])
  const retryRefresh = () =>
    Promise.all([
      ...(refreshError ? [refresh()] : []),
      ...(managerRefreshError ? [refreshManagers()] : []),
    ])
  const closeDialog = () => {
    if (!busy) {
      setDialog(null)
      setAssignment(null)
      setFormError('')
    }
  }
  const openForm = (team = null) => {
    setForm(team ? { ...blankTeam, ...team, founded_year: team.founded_year ?? '' } : blankTeam)
    setFormError('')
    setDialog({ mode: team ? 'edit' : 'create', team })
  }
  const save = async (event) => {
    event.preventDefault()
    if (
      dialog.team?.manager &&
      form.status !== 'ACTIVE' &&
      !window.confirm(
        'This status change will remove the team’s current manager assignment. Continue?',
      )
    )
      return
    setBusy(true)
    setFormError('')
    setNotice(null)
    const { local_name, team_name, slug, description, accent_color, status, founded_year } = form
    const body = {
      local_name,
      team_name,
      description,
      accent_color,
      status,
      founded_year: founded_year === '' ? null : Number(founded_year),
    }
    if (slug.trim()) body.slug = slug.trim()
    try {
      await ensureCsrf()
      if (dialog.mode === 'edit') await api.patch(`/admin/teams/${dialog.team.id}/`, body)
      else await api.post('/admin/teams/', body)
      setDialog(null)
      setNotice({
        type: 'success',
        text: dialog.mode === 'edit' ? 'Team details saved.' : 'Team created successfully.',
      })
      if (dialog.team?.manager && form.status !== 'ACTIVE') await refreshAppointments()
      else await refresh()
    } catch (err) {
      setFormError(errorMessage(err, 'The team could not be saved.'))
    } finally {
      setBusy(false)
    }
  }
  const saveAssignment = async (event) => {
    event.preventDefault()
    if (!assignment.managerId) return
    setBusy(true)
    setFormError('')
    setNotice(null)
    try {
      await ensureCsrf()
      await api.post(`/admin/managers/${assignment.managerId}/assignment/`, {
        action: assignment.team.manager ? 'replace' : 'assign',
        team_id: assignment.team.id,
      })
      setNotice({
        type: 'success',
        text: assignment.team.manager
          ? 'Manager replaced successfully.'
          : 'Manager assigned successfully.',
      })
      setAssignment(null)
      await refreshAppointments()
    } catch (err) {
      setFormError(errorMessage(err, 'The manager assignment could not be updated.'))
    } finally {
      setBusy(false)
    }
  }
  const withdraw = async (team) => {
    if (
      !window.confirm(
        `Remove ${team.manager.name}’s assignment to ${team.display_name}? The manager account and team will be retained.`,
      )
    )
      return
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.post(`/admin/managers/${team.manager.id}/assignment/`, { action: 'withdraw' })
      setNotice({ type: 'success', text: 'Manager assignment removed.' })
      await refreshAppointments()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const remove = async (team) => {
    if (
      !window.confirm(
        `Delete ${team.display_name}? Players and manager accounts will be retained without a team. This cannot be undone.`,
      )
    )
      return
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.delete(`/admin/teams/${team.id}/`)
      setNotice({ type: 'success', text: `${team.display_name} deleted.` })
      if (team.manager) await refreshAppointments()
      else await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'The team could not be deleted.') })
    } finally {
      setBusy(false)
    }
  }
  const update = (event) => setForm({ ...form, [event.target.name]: event.target.value })

  if (error) return <LoadError message={error} onRetry={retry} />
  if (managerError) return <LoadError message={managerError} onRetry={retryManagers} />
  if (!payload || !managers) return <PageLoader label="Loading teams" />
  return (
    <div>
      <div className="admin-actions-row">
        <div className="admin-tabs">
          {[
            ['', 'All teams'],
            ...statuses.map((status) => [status, status[0] + status.slice(1).toLowerCase()]),
          ].map(([value, label]) => (
            <button
              key={value}
              className={filters.status === value ? 'active' : ''}
              aria-pressed={filters.status === value}
              onClick={() => setFilters({ ...filters, status: value, page: 1 })}
            >
              {label}
              {!value && <span>{payload.count}</span>}
            </button>
          ))}
        </div>
        <button
          className="button admin-primary"
          onClick={() => openForm()}
          disabled={actionsDisabled}
        >
          <FiPlus /> Create team
        </button>
      </div>
      {notice && (
        <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
          {notice.text}
        </InlineAlert>
      )}
      <RefreshError
        message={refreshError || managerRefreshError}
        onRetry={retryRefresh}
        loading={loading || managersLoading}
      />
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
              aria-label="Search teams"
              value={draftQuery}
              onChange={(event) => setDraftQuery(event.target.value)}
              placeholder="Search team or suburb"
            />
          </label>
          <select
            aria-label="Filter team status"
            value={filters.status}
            onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}
          >
            <option value="">All statuses</option>
            {statuses.map((status) => (
              <option key={status} value={status}>
                {status[0] + status.slice(1).toLowerCase()}
              </option>
            ))}
          </select>
          <button className="button admin-primary">
            <FiFilter /> Apply
          </button>
          <button
            type="button"
            className="button subtle"
            onClick={() => {
              setDraftQuery('')
              setFilters({ q: '', status: '', page: 1 })
            }}
          >
            Reset
          </button>
        </form>
        <div role="table" aria-label="Teams" className="admin-table teams-table">
          <div role="row" className="admin-tr admin-th">
            <span role="columnheader">Club</span>
            <span role="columnheader">Manager</span>
            <span role="columnheader">Roster</span>
            <span role="columnheader">Lineup</span>
            <span role="columnheader">Status</span>
            <span role="columnheader">Operations</span>
          </div>
          {payload.results.map((team) => (
            <div role="row" className="admin-tr" key={team.id}>
              <span role="cell" className="admin-team-cell">
                <i style={{ background: team.accent_color }}>
                  {team.local_name[0]}
                  {team.team_name[0]}
                </i>
                <span>
                  <b>{team.display_name}</b>
                  <small>{team.slug}</small>
                </span>
              </span>
              <span role="cell" className="manager-controls">
                {team.manager ? (
                  <>
                    <span className="manager-label">
                      <FiShield />
                      {team.manager.name}
                      <small>#{team.manager.legacy_manager_id}</small>
                    </span>
                    <span>
                      <button
                        className="small-action"
                        aria-label={`Replace manager of ${team.display_name}`}
                        disabled={actionsDisabled || team.status !== 'ACTIVE'}
                        onClick={() => {
                          setFormError('')
                          setAssignment({ team, managerId: '' })
                        }}
                      >
                        Replace
                      </button>
                      <button
                        className="small-action danger"
                        aria-label={`Remove manager of ${team.display_name}`}
                        disabled={actionsDisabled}
                        onClick={() => withdraw(team)}
                      >
                        Remove assignment
                      </button>
                    </span>
                  </>
                ) : team.status === 'ACTIVE' ? (
                  <button
                    className="small-action"
                    aria-label={`Assign manager to ${team.display_name}`}
                    disabled={actionsDisabled}
                    onClick={() => {
                      setFormError('')
                      setAssignment({ team, managerId: '' })
                    }}
                  >
                    Assign manager
                  </button>
                ) : (
                  <small>No appointment available</small>
                )}
              </span>
              <span role="cell">
                <b>{team.player_count}</b>
                <small>players</small>
              </span>
              <span role="cell">
                <b>{team.active_count}/5</b>
                <div className="mini-progress">
                  <i
                    style={{ width: `${team.active_count * 20}%`, background: team.accent_color }}
                  />
                </div>
              </span>
              <span role="cell">
                <i className={`status-pill ${team.status.toLowerCase()}`}>
                  {team.status.toLowerCase()}
                </i>
              </span>
              <span role="cell" className="operation-cell">
                <button
                  className="small-action"
                  aria-label={`Edit ${team.display_name}`}
                  onClick={() => openForm(team)}
                  disabled={actionsDisabled}
                >
                  <FiEdit2 /> Edit
                </button>
                {team.status === 'ACTIVE' && (
                  <a
                    className="icon-button"
                    href={`/teams/${team.slug}`}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`Open ${team.display_name} public page`}
                  >
                    <FiExternalLink />
                  </a>
                )}
                <button
                  className="icon-button danger"
                  type="button"
                  aria-label={`Delete ${team.display_name}`}
                  onClick={() => remove(team)}
                  disabled={actionsDisabled}
                >
                  <FiTrash2 />
                </button>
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
        <TeamForm
          statuses={statuses}
          dialog={dialog}
          form={form}
          formError={formError}
          busy={busy}
          actionsDisabled={actionsDisabled}
          onClose={closeDialog}
          onSubmit={save}
          onChange={update}
        />
      )}
      {assignment && (
        <ManagerAssignmentDialog
          assignment={assignment}
          eligibleManagers={eligibleManagers}
          formError={formError}
          busy={busy}
          actionsDisabled={actionsDisabled}
          onClose={closeDialog}
          onSubmit={saveAssignment}
          onManagerChange={(managerId) => setAssignment({ ...assignment, managerId })}
        />
      )}
    </div>
  )
}
