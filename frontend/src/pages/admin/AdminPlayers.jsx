import PlayerForm from '../../components/admin/PlayerForm.jsx'
import { useCallback, useState } from 'react'
import { FiEdit2, FiFilter, FiPlus, FiSearch, FiTrash2 } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import { fetchTeamOptions } from '../../api/admin.js'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const blankPlayer = {
  first_name: '',
  last_name: '',
  position: 'Fullback',
  jersey_number: '',
  team: '',
  status: 'ACTIVE',
}

export default function AdminPlayers() {
  const [filters, setFilters] = useState({ q: '', status: '', team: '', page: 1 })
  const [draftQuery, setDraftQuery] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingPlayer, setEditingPlayer] = useState(null)
  const [formError, setFormError] = useState('')
  const [form, setForm] = useState(blankPlayer)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  const requestPlayers = useCallback(
    async (signal) => {
      const { data } = await api.get('/admin/players/', { params: filters, signal })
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
  } = useApiResource(requestPlayers, 'The player registry could not be loaded.')
  const {
    data: teams,
    error: teamError,
    retry: retryTeams,
  } = useApiResource(fetchTeamOptions, 'The complete team list could not be loaded.')

  const actionsDisabled = busy || loading || Boolean(refreshError)

  const openForm = (player = null) => {
    setEditingPlayer(player)
    setForm(
      player
        ? {
            first_name: player.first_name,
            last_name: player.last_name,
            position: player.position,
            jersey_number: player.jersey_number ?? '',
            team: player.team ?? '',
            status: player.status,
          }
        : blankPlayer,
    )
    setFormError('')
    setShowForm(true)
  }
  const closeForm = () => {
    if (busy) return
    setShowForm(false)
    setEditingPlayer(null)
    setForm(blankPlayer)
    setFormError('')
  }
  const save = async (event) => {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setFormError('')
    setNotice(null)
    try {
      await ensureCsrf()
      const values = {
        ...form,
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        team: form.team || null,
        jersey_number: form.jersey_number === '' ? null : Number(form.jersey_number),
      }
      if (editingPlayer) {
        await api.patch(`/admin/players/${editingPlayer.id}/`, values)
      } else {
        await api.post('/admin/players/', values)
      }
      setShowForm(false)
      setEditingPlayer(null)
      setForm(blankPlayer)
      setNotice({
        type: 'success',
        text: editingPlayer ? 'Player details saved.' : 'Player registered.',
      })
      await refresh()
    } catch (err) {
      setFormError(errorMessage(err, 'The player could not be saved. Please try again.'))
    } finally {
      setBusy(false)
    }
  }
  const setStatus = async (player, next) => {
    setBusy(true)
    try {
      await ensureCsrf()
      await api.patch(`/admin/players/${player.id}/`, { status: next })
      setNotice({ type: 'success', text: `${player.full_name} set to ${next.toLowerCase()}.` })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const remove = async (player) => {
    if (!window.confirm(`Delete ${player.full_name}? This cannot be undone.`)) return
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.delete(`/admin/players/${player.id}/`)
      setNotice({ type: 'success', text: `${player.full_name} deleted.` })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'The player could not be deleted.') })
    } finally {
      setBusy(false)
    }
  }

  if (error) return <LoadError message={error} onRetry={retry} />
  if (teamError) return <LoadError message={teamError} onRetry={retryTeams} />
  if (!payload || !teams) return <PageLoader label="Loading player registry" />
  return (
    <div>
      <div className="admin-actions-row">
        <div className="admin-tabs">
          <button
            className={!filters.status ? 'active' : ''}
            aria-pressed={!filters.status}
            onClick={() => setFilters({ ...filters, status: '', page: 1 })}
          >
            Registry <span>{payload.count}</span>
          </button>
          <button
            className={filters.status === 'ACTIVE' ? 'active' : ''}
            aria-pressed={filters.status === 'ACTIVE'}
            onClick={() => setFilters({ ...filters, status: 'ACTIVE', page: 1 })}
          >
            Active
          </button>
          <button
            className={filters.status === 'INJURED' ? 'active' : ''}
            aria-pressed={filters.status === 'INJURED'}
            onClick={() => setFilters({ ...filters, status: 'INJURED', page: 1 })}
          >
            Injured
          </button>
          <button
            className={filters.status === 'SUSPENDED' ? 'active' : ''}
            aria-pressed={filters.status === 'SUSPENDED'}
            onClick={() => setFilters({ ...filters, status: 'SUSPENDED', page: 1 })}
          >
            Suspended
          </button>
        </div>
        <button
          className="button admin-primary"
          onClick={() => openForm()}
          disabled={actionsDisabled}
        >
          <FiPlus /> Register player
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
              aria-label="Search players"
              value={draftQuery}
              onChange={(event) => setDraftQuery(event.target.value)}
              placeholder="Search name or position"
            />
          </label>
          <select
            aria-label="Filter players by team"
            value={filters.team}
            onChange={(event) => setFilters({ ...filters, team: event.target.value, page: 1 })}
          >
            <option value="">All teams</option>
            {teams.map((team) => (
              <option value={team.id} key={team.id}>
                {team.display_name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter player status"
            value={filters.status}
            onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}
          >
            <option value="">All statuses</option>
            {['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => (
              <option key={value}>{value}</option>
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
              setFilters({ q: '', status: '', team: '', page: 1 })
            }}
          >
            Reset
          </button>
        </form>
        <div role="table" aria-label="Players" className="admin-table players-table">
          <div role="row" className="admin-tr admin-th">
            <span role="columnheader">Player</span>
            <span role="columnheader">Team</span>
            <span role="columnheader">Position</span>
            <span role="columnheader">Jersey</span>
            <span role="columnheader">Squad</span>
            <span role="columnheader">Actions</span>
          </div>
          {payload.results.map((player) => (
            <div role="row" className="admin-tr" key={player.id}>
              <span role="cell" className="person-cell">
                <i className="avatar mini">
                  {player.first_name[0]}
                  {player.last_name[0]}
                </i>
                <span>
                  <b>{player.full_name}</b>
                  <small>ID #{player.id}</small>
                </span>
              </span>
              <span role="cell">{player.team_name || <i className="muted">Free agent</i>}</span>
              <span role="cell">{player.position}</span>
              <span role="cell">#{player.jersey_number || '—'}</span>
              <span role="cell">
                <i className={player.active_slot ? 'status-pill active' : 'status-pill'}>
                  {player.active_slot ? `Active · ${player.active_slot}` : 'Waitlist'}
                </i>
              </span>
              <span role="cell" className="operation-cell">
                <select
                  aria-label={`Status for ${player.full_name}`}
                  value={player.status}
                  onChange={(event) => setStatus(player, event.target.value)}
                  disabled={actionsDisabled}
                >
                  {['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
                <button
                  className="button subtle player-edit-button"
                  type="button"
                  aria-label={`Edit ${player.full_name}`}
                  onClick={() => openForm(player)}
                  disabled={actionsDisabled}
                >
                  <FiEdit2 /> Edit
                </button>
                <button
                  className="icon-button danger"
                  type="button"
                  aria-label={`Delete ${player.full_name}`}
                  onClick={() => remove(player)}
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
      {showForm && (
        <PlayerForm
          editingPlayer={editingPlayer}
          form={form}
          teams={teams}
          formError={formError}
          busy={busy}
          actionsDisabled={actionsDisabled}
          onClose={closeForm}
          onSubmit={save}
          onFieldChange={(field, value) => setForm((current) => ({ ...current, [field]: value }))}
        />
      )}
    </div>
  )
}
