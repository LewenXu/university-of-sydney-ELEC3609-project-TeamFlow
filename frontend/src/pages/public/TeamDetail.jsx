import { useCallback, useMemo, useState } from 'react'
import { FiArrowLeft, FiHeart, FiShield, FiUsers } from 'react-icons/fi'
import { Link, useNavigate, useParams } from 'react-router-dom'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import { useAuth } from '../../components/AuthContext.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function TeamDetail() {
  const { slug } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const requestTeam = useCallback(
    async (signal) => {
      const { data } = await api.get(`/teams/${slug}/`, { signal })
      return data
    },
    [slug],
  )
  const {
    data: team,
    error,
    retry,
    setData: setTeam,
  } = useApiResource(requestTeam, 'This team could not be loaded.')

  const activeIds = useMemo(
    () => new Set(team?.active_slots.map((slot) => slot.player.id) || []),
    [team],
  )
  const waitlist = team?.players.filter((player) => !activeIds.has(player.id)) || []

  const toggleFavourite = async () => {
    if (!user) return navigate('/login', { state: { from: { pathname: `/teams/${slug}` } } })
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      const { data } = team.is_favourite
        ? await api.delete(`/favourites/${team.id}/`)
        : await api.post(`/favourites/${team.id}/`)
      setTeam((current) => ({ ...current, is_favourite: data.is_favourite }))
      setNotice({
        type: 'success',
        text: data.is_favourite
          ? 'Club added to your favourites.'
          : 'Club removed from your favourites.',
      })
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'Your favourite could not be updated.') })
    } finally {
      setBusy(false)
    }
  }

  if (error)
    return (
      <div className="section-wrap error-page">
        <LoadError message={error} onRetry={retry} />
        <Link to="/teams" className="button primary">
          Back to teams
        </Link>
      </div>
    )
  if (!team) return <PageLoader label="Opening club profile" />

  const slotMap = Object.fromEntries(
    team.active_slots.map((slot) => [slot.slot_number, slot.player]),
  )
  return (
    <div className="club-page" style={{ '--club-accent': team.accent_color }}>
      <section className="club-masthead">
        <div className="section-wrap">
          <Link to="/teams" className="back-link">
            <FiArrowLeft /> All teams
          </Link>
          {notice && (
            <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
              {notice.text}
            </InlineAlert>
          )}
          <div className="club-heading">
            <span className="club-crest">
              {team.local_name[0]}
              {team.team_name[0]}
            </span>
            <div>
              <span className="eyebrow">
                {team.local_name} · EST. {team.founded_year}
              </span>
              <h1>{team.team_name}</h1>
              <p>{team.description}</p>
            </div>
            {(!user || user.role === 'USER') && (
              <button
                className={team.is_favourite ? 'button favourite active' : 'button favourite'}
                onClick={toggleFavourite}
                disabled={busy}
              >
                <FiHeart />{' '}
                {busy ? 'Updating…' : team.is_favourite ? 'Remove favourite' : 'Follow club'}
              </button>
            )}
          </div>
          <div className="club-facts">
            <span>
              <FiUsers />
              <b>{team.player_count}</b> registered players
            </span>
            <span>
              <FiShield />
              <b>{team.active_count}/5</b> active lineup
            </span>
            <span>
              <i className="status-dot" />
              <b>{team.manager?.name || 'Vacant'}</b> manager
            </span>
          </div>
        </div>
      </section>
      <section className="section-wrap roster-layout">
        <div>
          <div className="section-heading">
            <span className="eyebrow">MATCHDAY UNIT</span>
            <h2>Active five</h2>
            <p>The club's current active selection, updated by its manager.</p>
          </div>
          <div className="lineup-grid">
            {[1, 2, 3, 4, 5].map((number) => {
              const player = slotMap[number]
              return (
                <article key={number} className={player ? 'lineup-player' : 'lineup-player empty'}>
                  <span>{number}</span>
                  {player ? (
                    <>
                      <div className="avatar" style={{ '--avatar': team.accent_color }}>
                        {player.first_name[0]}
                        {player.last_name[0]}
                      </div>
                      <h3>{player.full_name}</h3>
                      <p>{player.position}</p>
                      <small>#{player.jersey_number || '—'}</small>
                    </>
                  ) : (
                    <>
                      <div className="avatar">—</div>
                      <h3>Open slot</h3>
                      <p>Awaiting selection</p>
                    </>
                  )}
                </article>
              )
            })}
          </div>
          <div className="section-heading compact">
            <span className="eyebrow">FULL ROSTER</span>
            <h2>Squad directory</h2>
          </div>
          <div className="public-roster-table">
            <div className="roster-row heading">
              <span>Player</span>
              <span>Position</span>
              <span>Jersey</span>
              <span>Status / selection</span>
            </div>
            {team.players.map((player) => (
              <div className="roster-row" key={player.id}>
                <span>
                  <i className="avatar mini" style={{ '--avatar': team.accent_color }}>
                    {player.first_name[0]}
                    {player.last_name[0]}
                  </i>
                  <b>{player.full_name}</b>
                </span>
                <span>{player.position}</span>
                <span>#{player.jersey_number || '—'}</span>
                <span>
                  <i className={`status-pill ${player.status.toLowerCase()}`}>
                    {player.status.toLowerCase()}
                  </i>
                  <small>{activeIds.has(player.id) ? 'Active five' : 'Waitlist'}</small>
                </span>
              </div>
            ))}
          </div>
        </div>
        <aside className="club-aside">
          <div className="aside-card">
            <span className="eyebrow">TEAM MANAGER</span>
            {team.manager ? (
              <>
                <div className="manager-avatar">{team.manager.name.slice(0, 2).toUpperCase()}</div>
                <h3>{team.manager.name}</h3>
                <p>Manager ID #{team.manager.legacy_manager_id}</p>
                <span className="verified">
                  <FiShield /> Verified club operator
                </span>
              </>
            ) : (
              <>
                <h3>Position vacant</h3>
                <p>This active club is currently available to an authorised manager.</p>
              </>
            )}
          </div>
          <div className="aside-card">
            <span className="eyebrow">WAITLIST</span>
            <strong className="aside-number">{waitlist.length}</strong>
            <p>signed players outside the active five</p>
            {waitlist.length ? (
              <ul className="public-waitlist">
                {waitlist.map((player) => (
                  <li key={player.id}>
                    <b>{player.full_name}</b>
                    <small>{player.status.toLowerCase()}</small>
                  </li>
                ))}
              </ul>
            ) : (
              <p>No players are currently waitlisted.</p>
            )}
          </div>
          <div className="aside-card dark">
            <span>OPEN DATA</span>
            <h3>Use the league feed</h3>
            <p>
              Machine-readable team and roster data is available through XML and SOAP endpoints.
            </p>
            <a href="/services/league.xml" target="_blank" rel="noreferrer">
              Open XML service →
            </a>
          </div>
        </aside>
      </section>
    </div>
  )
}
