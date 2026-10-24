import { useCallback } from 'react'
import {
  FiArrowRight,
  FiCheckCircle,
  FiClock,
  FiRefreshCw,
  FiShield,
  FiUsers,
} from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api from '../../api/client.js'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import StatCard from '../../components/StatCard.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function ManagerDashboard() {
  const requestDashboard = useCallback(async (signal) => {
    const { data: payload } = await api.get('/manager/dashboard/', { signal })
    return payload
  }, [])
  const { data, error, retry } = useApiResource(
    requestDashboard,
    'The manager workspace could not be loaded.',
  )
  if (error)
    return (
      <div className="manager-page">
        <LoadError message={error} onRetry={retry} />
      </div>
    )
  if (!data) return <PageLoader label="Loading manager workspace" />
  const { manager, metrics } = data

  return (
    <div className="manager-page">
      <header className="manager-page-header">
        <div>
          <span className="eyebrow">MANAGER WORKSPACE</span>
          <h1>Welcome, {manager.user.first_name}.</h1>
          <p>Manager ID #{manager.legacy_manager_id} · Your operational view for today.</p>
        </div>
        <span className="workspace-status">
          <i /> Data synced
        </span>
      </header>
      <section className="manager-stat-grid">
        <StatCard
          icon={<FiUsers />}
          label="Registered players"
          value={metrics.players}
          hint="Current club roster"
          tone="blue"
        />
        <StatCard
          icon={<FiCheckCircle />}
          label="Active lineup"
          value={`${metrics.active}/5`}
          hint="Match-ready positions"
          tone="green"
        />
        <StatCard
          icon={<FiClock />}
          label="Waitlist"
          value={metrics.waitlist}
          hint="Players without an active slot"
          tone="amber"
        />
        <StatCard
          icon={<FiShield />}
          label="Open clubs"
          value={metrics.open_teams}
          hint="Eligible for assignment"
          tone="purple"
        />
      </section>
      {manager.team ? (
        <section
          className="manager-team-hero"
          style={{ '--club-accent': manager.team.accent_color }}
        >
          <div className="manager-team-crest">
            {manager.team.local_name[0]}
            {manager.team.team_name[0]}
          </div>
          <div>
            <span className="eyebrow">CURRENT APPOINTMENT</span>
            <h2>{manager.team.display_name}</h2>
            <p>{manager.team.description}</p>
            <div className="manager-team-meta">
              <span>
                <FiUsers /> {manager.team.player_count} players
              </span>
              <span>
                <FiCheckCircle /> {manager.team.active_count}/5 selected
              </span>
            </div>
          </div>
          <div className="manager-team-actions">
            <Link className="button light" to="/manager/roster">
              Manage roster <FiArrowRight />
            </Link>
            <Link className="button glass" to="/manager/assignment">
              <FiRefreshCw /> Manage appointment
            </Link>
          </div>
        </section>
      ) : (
        <section className="no-team-banner">
          <div>
            <FiShield />
            <span>
              <h2>No team assigned</h2>
              <p>Select an available club to unlock player and lineup management.</p>
            </span>
          </div>
          <Link className="button primary" to="/manager/assignment">
            Choose a team <FiArrowRight />
          </Link>
        </section>
      )}
      <section className="manager-panel-grid">
        <article className="manager-panel">
          <div className="panel-heading">
            <span>
              <small>QUICK ACTION</small>
              <h2>Roster operations</h2>
            </span>
            <FiUsers />
          </div>
          <p>
            Sign a new player, move a waitlisted player into the active five or return an active
            player without deleting them.
          </p>
          <Link to="/manager/roster" className="text-link">
            Open roster management <FiArrowRight />
          </Link>
        </article>
        <article className="manager-panel">
          <div className="panel-heading">
            <span>
              <small>ASSIGNMENT</small>
              <h2>Club appointment</h2>
            </span>
            <FiRefreshCw />
          </div>
          <p>
            Withdraw from your current appointment before accepting another active, unmanaged club.
          </p>
          <Link to="/manager/assignment" className="text-link">
            Manage assignment <FiArrowRight />
          </Link>
        </article>
      </section>
      <section className="available-clubs-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">LEAGUE AVAILABILITY</span>
            <h2>Open manager appointments</h2>
          </div>
          <span>{data.available_teams.length} available</span>
        </div>
        <div className="compact-team-list">
          {data.available_teams.slice(0, 4).map((team) => (
            <div key={team.id}>
              <i style={{ background: team.accent_color }}>
                {team.local_name[0]}
                {team.team_name[0]}
              </i>
              <span>
                <b>{team.display_name}</b>
                <small>{team.player_count} registered players</small>
              </span>
              <Link to="/manager/assignment">
                Review <FiArrowRight />
              </Link>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
