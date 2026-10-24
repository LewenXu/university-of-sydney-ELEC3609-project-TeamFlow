import { useCallback, useMemo, useState } from 'react'
import { FiArrowRight, FiPlus, FiSearch, FiUserMinus, FiUsers, FiX } from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import AccessibleModal from '../../components/AccessibleModal.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const emptyForm = { first_name: '', last_name: '', position: 'Fullback', jersey_number: '' }

function SlotAssignment({ player, emptySlots, busy, onAssign }) {
  const [selected, setSelected] = useState('')
  if (player.status !== 'ACTIVE') return <small>Only active players can be selected</small>
  if (!emptySlots.length) return <small>Lineup full — return a player first</small>
  const value = emptySlots.includes(Number(selected)) ? selected : ''
  return (
    <span className="slot-assignment">
      <select
        value={value}
        onChange={(event) => setSelected(event.target.value)}
        aria-label={`Active slot for ${player.full_name}`}
        disabled={busy}
      >
        <option value="">Choose empty slot</option>
        {emptySlots.map((number) => (
          <option key={number} value={number}>
            Slot {number}
          </option>
        ))}
      </select>
      <button
        className="small-action"
        disabled={busy || !value}
        onClick={() => onAssign(player.id, value)}
      >
        Assign
      </button>
    </span>
  )
}

export default function RosterManagement() {
  const [query, setQuery] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  const requestRoster = useCallback(async (signal) => {
    try {
      const { data } = await api.get('/manager/roster/', { signal })
      return data
    } catch (error) {
      if (error.response?.status === 409) return { noTeam: true }
      throw error
    }
  }, [])
  const {
    data,
    error: loadError,
    refreshError,
    loading,
    retry: load,
    refresh,
  } = useApiResource(requestRoster, 'The roster could not be loaded. Please try again.')
  const actionsDisabled = busy || loading || Boolean(refreshError)

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return (data?.waitlist || []).filter((player) =>
      `${player.full_name} ${player.position}`.toLowerCase().includes(needle),
    )
  }, [data, query])

  const createPlayer = async (event) => {
    event.preventDefault()
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.post('/manager/players/', { ...form, jersey_number: form.jersey_number || null })
      setForm(emptyForm)
      setShowForm(false)
      setNotice({ type: 'success', text: 'Player signed and added to the waitlist.' })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const assign = async (playerId, slotNumber) => {
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.post('/manager/lineup/', { player_id: playerId, slot_number: Number(slotNumber) })
      setNotice({ type: 'success', text: 'Active lineup updated.' })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const waitlist = async (playerId) => {
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.post(`/manager/players/${playerId}/waitlist/`)
      setNotice({ type: 'success', text: 'Player returned to the waitlist and remains signed.' })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }

  if (loadError) {
    return (
      <div className="manager-page">
        <LoadError message={loadError} onRetry={() => load()} />
      </div>
    )
  }
  if (!data) return <PageLoader label="Loading roster" />
  if (data.noTeam)
    return (
      <div className="manager-page">
        <EmptyState
          title="Choose a club first"
          body="Roster tools unlock after you accept an available team assignment."
          action={
            <Link className="button primary" to="/manager/assignment">
              Choose a team <FiArrowRight />
            </Link>
          }
        />
      </div>
    )
  const emptySlots = data.active_slots
    .filter((slot) => !slot.player)
    .map((slot) => slot.slot_number)
  const activeIds = new Set(
    data.active_slots.filter((slot) => slot.player).map((slot) => slot.player.id),
  )

  return (
    <div className="manager-page roster-page">
      <header className="manager-page-header">
        <div>
          <span className="eyebrow">
            {data.team.local_name} · {data.team.team_name}
          </span>
          <h1>Roster & active five</h1>
          <p>Manage your complete squad and choose up to five active players.</p>
        </div>
        <button
          className="button primary"
          onClick={() => setShowForm(true)}
          disabled={actionsDisabled}
        >
          <FiPlus /> Sign player
        </button>
      </header>
      {notice && (
        <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
          {notice.text}
        </InlineAlert>
      )}
      <RefreshError message={refreshError} onRetry={refresh} loading={loading} />
      <section className="lineup-board">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">ACTIVE LINEUP</span>
            <h2>Five match-ready slots</h2>
          </div>
          <span className="lineup-count">
            {data.active_slots.filter((slot) => slot.player).length} / 5 filled
          </span>
        </div>
        <div className="manager-lineup-grid">
          {data.active_slots.map((slot) => (
            <article
              key={slot.slot_number}
              className={slot.player ? 'slot-card filled' : 'slot-card'}
            >
              <span className="slot-number">SLOT {slot.slot_number}</span>
              {slot.player ? (
                <>
                  <div className="avatar" style={{ '--avatar': data.team.accent_color }}>
                    {slot.player.first_name[0]}
                    {slot.player.last_name[0]}
                  </div>
                  <h3>{slot.player.full_name}</h3>
                  <p>
                    {slot.player.position} · #{slot.player.jersey_number || '—'}
                  </p>
                  <button
                    className="button danger-soft"
                    disabled={actionsDisabled}
                    onClick={() => waitlist(slot.player.id)}
                  >
                    <FiUserMinus /> Return to waitlist
                  </button>
                </>
              ) : (
                <>
                  <div className="empty-slot-icon">
                    <FiPlus />
                  </div>
                  <h3>Open selection</h3>
                  <p>Assign from the waitlist below.</p>
                </>
              )}
            </article>
          ))}
        </div>
      </section>
      <section className="roster-table-panel">
        <div className="panel-heading roster-toolbar">
          <div>
            <span className="eyebrow">WAITLIST</span>
            <h2>Players outside the active five</h2>
            <p>
              All signed players without a slot appear here, including injured, suspended and
              released players.
            </p>
          </div>
          <label className="table-search">
            <FiSearch />
            <input
              aria-label="Search waitlist"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search player or position"
            />
          </label>
        </div>
        <div className="data-table roster-manager-table">
          <div className="table-row table-head">
            <span>Player</span>
            <span>Position</span>
            <span>Jersey</span>
            <span>Assign empty slot</span>
            <span>Status</span>
          </div>
          {filtered.length ? (
            filtered.map((player) => (
              <div className="table-row" key={player.id}>
                <span className="person-cell">
                  <i className="avatar mini" style={{ '--avatar': data.team.accent_color }}>
                    {player.first_name[0]}
                    {player.last_name[0]}
                  </i>
                  <b>{player.full_name}</b>
                </span>
                <span>{player.position}</span>
                <span>#{player.jersey_number || '—'}</span>
                <span>
                  <SlotAssignment
                    player={player}
                    emptySlots={emptySlots}
                    busy={actionsDisabled}
                    onAssign={assign}
                  />
                </span>
                <span>
                  <i className={`status-pill ${player.status.toLowerCase()}`}>
                    {player.status.toLowerCase()}
                  </i>
                </span>
              </div>
            ))
          ) : (
            <div className="table-empty">No waitlisted players match your search.</div>
          )}
        </div>
      </section>
      <section className="roster-table-panel complete-roster">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">COMPLETE ROSTER</span>
            <h2>Every signed player</h2>
            <p>{data.all_players.length} players currently belong to your club.</p>
          </div>
        </div>
        <div className="data-table roster-manager-table">
          <div className="table-row table-head">
            <span>Player</span>
            <span>Position</span>
            <span>Jersey</span>
            <span>Selection</span>
            <span>Status</span>
          </div>
          {data.all_players.length ? (
            data.all_players.map((player) => (
              <div className="table-row" key={player.id}>
                <span>
                  <b>{player.full_name}</b>
                </span>
                <span>{player.position}</span>
                <span>#{player.jersey_number || '—'}</span>
                <span>{activeIds.has(player.id) ? `Slot ${player.active_slot}` : 'Waitlist'}</span>
                <span>
                  <i className={`status-pill ${player.status.toLowerCase()}`}>
                    {player.status.toLowerCase()}
                  </i>
                </span>
              </div>
            ))
          ) : (
            <div className="table-empty">No players have been signed yet.</div>
          )}
        </div>
      </section>
      {showForm && (
        <AccessibleModal
          labelledBy="sign-player-title"
          onClose={() => !busy && setShowForm(false)}
          onSubmit={createPlayer}
        >
          <button
            type="button"
            className="modal-close"
            aria-label="Close dialog"
            disabled={actionsDisabled}
            onClick={() => setShowForm(false)}
          >
            <FiX />
          </button>
          <span className="eyebrow">NEW SIGNING</span>
          <h2 id="sign-player-title">Add player to waitlist</h2>
          <p>
            New players start Active and stay signed when moved between the waitlist and active
            five.
          </p>
          {notice?.type === 'error' && <InlineAlert type="error">{notice.text}</InlineAlert>}
          <div className="form-grid">
            <label>
              First name
              <input
                required
                maxLength="80"
                value={form.first_name}
                onChange={(event) => setForm({ ...form, first_name: event.target.value })}
              />
            </label>
            <label>
              Last name
              <input
                required
                maxLength="80"
                value={form.last_name}
                onChange={(event) => setForm({ ...form, last_name: event.target.value })}
              />
            </label>
            <label>
              Position
              <select
                value={form.position}
                onChange={(event) => setForm({ ...form, position: event.target.value })}
              >
                {['Fullback', 'Wing', 'Centre', 'Halfback', 'Forward'].map((position) => (
                  <option key={position}>{position}</option>
                ))}
              </select>
            </label>
            <label>
              Jersey number
              <input
                type="number"
                step="1"
                min="1"
                max="99"
                value={form.jersey_number}
                onChange={(event) => setForm({ ...form, jersey_number: event.target.value })}
              />
            </label>
          </div>
          <div className="modal-actions">
            <button
              type="button"
              className="button subtle"
              onClick={() => setShowForm(false)}
              disabled={actionsDisabled}
            >
              Cancel
            </button>
            <button className="button primary" disabled={actionsDisabled}>
              <FiPlus /> {busy ? 'Signing…' : 'Sign player'}
            </button>
          </div>
        </AccessibleModal>
      )}
    </div>
  )
}
