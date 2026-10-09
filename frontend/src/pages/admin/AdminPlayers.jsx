import { useCallback, useState } from 'react'
import { FiFilter, FiPlus, FiSearch, FiTrash2, FiUserCheck, FiX } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import AccessibleModal from '../../components/AccessibleModal.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'


const blankPlayer = { first_name: '', last_name: '', position: 'Fullback', jersey_number: '', team: '', status: 'ACTIVE' }

export default function AdminPlayers() {
  const [filters, setFilters] = useState({ q: '', status: '', team: '', page: 1 })
  const [draftQuery, setDraftQuery] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(blankPlayer)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  const requestPlayers = useCallback(async (signal) => {
    const [playersResponse, teamsResponse] = await Promise.all([
      api.get('/admin/players/', { params: filters, signal }),
      api.get('/admin/teams/', { params: { page_size: 100 }, signal }),
    ])
    return { payload: playersResponse.data, teams: teamsResponse.data.results }
  }, [filters])
  const { data, error, retry } = useApiResource(requestPlayers, 'The player registry could not be loaded.')
  const payload = data?.payload
  const teams = data?.teams || []

  const create = async (event) => {
    event.preventDefault(); setBusy(true); setNotice(null)
    try { await ensureCsrf(); await api.post('/admin/players/', { ...form, team: form.team || null, jersey_number: form.jersey_number || null }); setShowForm(false); setForm(blankPlayer); setNotice({ type: 'success', text: 'Player registered.' }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err) }) } finally { setBusy(false) }
  }
  const setStatus = async (player, next) => {
    setBusy(true)
    try { await ensureCsrf(); await api.patch(`/admin/players/${player.id}/`, { status: next }); setNotice({ type: 'success', text: `${player.full_name} set to ${next.toLowerCase()}.` }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err) }) } finally { setBusy(false) }
  }
  const remove = async (player) => {
    if (!window.confirm(`Delete ${player.full_name}? This cannot be undone.`)) return
    setBusy(true); setNotice(null)
    try { await ensureCsrf(); await api.delete(`/admin/players/${player.id}/`); setNotice({ type: 'success', text: `${player.full_name} deleted.` }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err, 'The player could not be deleted.') }) } finally { setBusy(false) }
  }

  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading player registry" />
  return (
    <div>
      <div className="admin-actions-row"><div className="admin-tabs"><button className={!filters.status ? 'active' : ''} aria-pressed={!filters.status} onClick={() => setFilters({ ...filters, status: '', page: 1 })}>Registry <span>{payload.count}</span></button><button className={filters.status === 'ACTIVE' ? 'active' : ''} aria-pressed={filters.status === 'ACTIVE'} onClick={() => setFilters({ ...filters, status: 'ACTIVE', page: 1 })}>Active</button><button className={filters.status === 'INJURED' ? 'active' : ''} aria-pressed={filters.status === 'INJURED'} onClick={() => setFilters({ ...filters, status: 'INJURED', page: 1 })}>Injured</button><button className={filters.status === 'SUSPENDED' ? 'active' : ''} aria-pressed={filters.status === 'SUSPENDED'} onClick={() => setFilters({ ...filters, status: 'SUSPENDED', page: 1 })}>Suspended</button></div><button className="button admin-primary" onClick={() => setShowForm(true)}><FiPlus /> Register player</button></div>
      {notice && <InlineAlert type={notice.type} onClose={() => setNotice(null)}>{notice.text}</InlineAlert>}
      <section className="admin-panel table-panel">
        <form className="admin-filterbar" onSubmit={(event) => { event.preventDefault(); setFilters({ ...filters, q: draftQuery, page: 1 }) }}><label className="table-search"><FiSearch /><input value={draftQuery} onChange={(event) => setDraftQuery(event.target.value)} placeholder="Search name or position" /></label><select value={filters.team} onChange={(event) => setFilters({ ...filters, team: event.target.value, page: 1 })}><option value="">All teams</option>{teams.map((team) => <option value={team.id} key={team.id}>{team.display_name}</option>)}</select><select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}><option value="">All statuses</option>{['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => <option key={value}>{value}</option>)}</select><button className="button admin-primary"><FiFilter /> Apply</button><button type="button" className="button subtle" onClick={() => { setDraftQuery(''); setFilters({ q: '', status: '', team: '', page: 1 }) }}>Reset</button></form>
        <div className="admin-table players-table"><div className="admin-tr admin-th"><span>Player</span><span>Team</span><span>Position</span><span>Jersey</span><span>Squad</span><span>Status control</span></div>{payload.results.map((player) => <div className="admin-tr" key={player.id}><span className="person-cell"><i className="avatar mini">{player.first_name[0]}{player.last_name[0]}</i><span><b>{player.full_name}</b><small>ID #{player.id}</small></span></span><span>{player.team_name || <i className="muted">Free agent</i>}</span><span>{player.position}</span><span>#{player.jersey_number || '—'}</span><span><i className={player.active_slot ? 'status-pill active' : 'status-pill'}>{player.active_slot ? `Active · ${player.active_slot}` : 'Waitlist'}</i></span><span className="operation-cell"><select aria-label={`Status for ${player.full_name}`} value={player.status} onChange={(event) => setStatus(player, event.target.value)} disabled={busy}>{['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => <option key={value}>{value}</option>)}</select><button className="icon-button danger" type="button" aria-label={`Delete ${player.full_name}`} onClick={() => remove(player)} disabled={busy}><FiTrash2 /></button></span></div>)}</div>
        <Pagination page={payload.page} totalPages={payload.total_pages} count={payload.count} onChange={(page) => setFilters({ ...filters, page })} />
      </section>
      {showForm && <AccessibleModal labelledBy="register-player-title" onClose={() => setShowForm(false)} onSubmit={create}><button type="button" className="modal-close" aria-label="Close dialog" onClick={() => setShowForm(false)}><FiX /></button><span className="eyebrow">PLAYER REGISTRY</span><h2 id="register-player-title">Register player</h2><p>Administrators may register a player to any club or leave them unassigned.</p><div className="form-grid"><label>First name<input required value={form.first_name} onChange={(event) => setForm({ ...form, first_name: event.target.value })} /></label><label>Last name<input required value={form.last_name} onChange={(event) => setForm({ ...form, last_name: event.target.value })} /></label><label>Team<select value={form.team} onChange={(event) => setForm({ ...form, team: event.target.value })}><option value="">Free agent</option>{teams.map((team) => <option value={team.id} key={team.id}>{team.display_name}</option>)}</select></label><label>Position<select value={form.position} onChange={(event) => setForm({ ...form, position: event.target.value })}>{['Fullback', 'Wing', 'Centre', 'Halfback', 'Forward'].map((position) => <option key={position}>{position}</option>)}</select></label><label>Jersey number<input type="number" min="1" max="99" value={form.jersey_number} onChange={(event) => setForm({ ...form, jersey_number: event.target.value })} /></label><label>Status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}>{['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => <option key={value}>{value}</option>)}</select></label></div><div className="modal-actions"><button type="button" className="button subtle" onClick={() => setShowForm(false)}>Cancel</button><button className="button admin-primary" disabled={busy}><FiUserCheck /> {busy ? 'Registering…' : 'Register player'}</button></div></AccessibleModal>}
    </div>
  )
}
