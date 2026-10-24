import { useState } from 'react'
import { FiArrowUpRight, FiHeart, FiUsers } from 'react-icons/fi'
import { Link, useNavigate } from 'react-router-dom'
import api, { ensureCsrf, errorMessage } from '../api/client.js'
import { useAuth } from './AuthContext.jsx'

export default function TeamCard({ team, onFavouriteChange }) {
  const [favourite, setFavourite] = useState(team.is_favourite)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const { user } = useAuth()
  const navigate = useNavigate()

  const toggle = async () => {
    if (!user) {
      navigate('/login', { state: { from: { pathname: `/teams/${team.slug}` } } })
      return
    }
    setBusy(true)
    setNotice('')
    try {
      await ensureCsrf()
      const { data } = favourite
        ? await api.delete(`/favourites/${team.id}/`)
        : await api.post(`/favourites/${team.id}/`)
      setFavourite(data.is_favourite)
      onFavouriteChange?.(team.id, data.is_favourite)
    } catch (err) {
      setNotice(errorMessage(err, 'Your favourite could not be updated.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="team-card" style={{ '--team-accent': team.accent_color }}>
      <div className="team-card-art">
        <span className="club-monogram">
          {team.local_name[0]}
          {team.team_name[0]}
        </span>
        {(!user || user.role === 'USER') && (
          <button
            className={favourite ? 'heart-button active' : 'heart-button'}
            onClick={toggle}
            disabled={busy}
            aria-label={favourite ? `Stop following ${team.team_name}` : `Follow ${team.team_name}`}
          >
            <FiHeart />
          </button>
        )}
        <span className={`team-status ${team.status.toLowerCase()}`}>
          <i /> {team.status.toLowerCase()} club
        </span>
      </div>
      <div className="team-card-body">
        <span className="eyebrow">
          {team.local_name} · Est. {team.founded_year || '—'}
        </span>
        <h3>{team.team_name}</h3>
        <p>{team.description}</p>
        <div className="team-meta">
          <span>
            <FiUsers /> {team.player_count} players
          </span>
          <span>{team.active_count}/5 lineup</span>
        </div>
        <div className="capacity-track">
          <i style={{ width: `${Math.min(100, team.active_count * 20)}%` }} />
        </div>
        {notice && (
          <p className="team-card-error" role="alert">
            {notice}
          </p>
        )}
        {team.status === 'ACTIVE' ? (
          <Link to={`/teams/${team.slug}`}>
            Open club profile <FiArrowUpRight />
          </Link>
        ) : (
          <p className="unavailable-profile">
            Public profile unavailable while this club is {team.status.toLowerCase()}.
          </p>
        )}
      </div>
    </article>
  )
}
