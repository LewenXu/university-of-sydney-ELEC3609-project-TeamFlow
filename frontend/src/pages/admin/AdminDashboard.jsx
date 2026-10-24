import { useCallback, useMemo } from 'react'
import {
  FiActivity,
  FiArrowUpRight,
  FiCheckCircle,
  FiShield,
  FiUserCheck,
  FiUsers,
} from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api from '../../api/client.js'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import StatCard from '../../components/StatCard.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function AdminDashboard() {
  const requestDashboard = useCallback(async (signal) => {
    const { data: payload } = await api.get('/admin/dashboard/', { signal })
    return payload
  }, [])
  const { data, error, retry } = useApiResource(
    requestDashboard,
    'Operations data could not be loaded.',
  )
  const maxCapacity = useMemo(
    () => Math.max(1, ...(data?.team_capacity.map((team) => team.player_count) || [1])),
    [data],
  )
  const roleGradient = useMemo(() => {
    if (!data?.stats.users) return '#e2e8f0'
    const colours = ['var(--red-600)', 'var(--purple-600)', 'var(--blue-600)']
    let end = 0
    const slices = data.user_roles.map((row, index) => {
      const start = end
      end += (row.value / data.stats.users) * 100
      return `${colours[index % colours.length]} ${start}% ${end}%`
    })
    return `conic-gradient(${slices.join(', ')})`
  }, [data])
  if (error) return <LoadError message={error} onRetry={retry} />
  if (!data) return <PageLoader label="Loading operations intelligence" />

  return (
    <div className="admin-dashboard">
      <section className="admin-stat-grid">
        <StatCard
          icon={<FiUsers />}
          label="Platform users"
          value={data.stats.users}
          hint={`${data.stats.active_users} active`}
          tone="blue"
        />
        <StatCard
          icon={<FiShield />}
          label="League teams"
          value={data.stats.teams}
          hint={`${data.stats.open_teams} open appointments`}
          tone="purple"
        />
        <StatCard
          icon={<FiUserCheck />}
          label="Player registry"
          value={data.stats.players}
          hint={`${data.stats.active_lineup} in active fives`}
          tone="green"
        />
        <StatCard
          icon={<FiCheckCircle />}
          label="Managers"
          value={data.stats.managers}
          hint="Verified operator accounts"
          tone="amber"
        />
      </section>

      <section className="admin-grid two-thirds">
        <article className="admin-panel">
          <div className="admin-panel-heading">
            <div>
              <span>ROSTER DISTRIBUTION</span>
              <h2>Club capacity</h2>
              <p>Registered players compared across the league.</p>
            </div>
            <Link to="/control/players" className="icon-button">
              <FiArrowUpRight />
            </Link>
          </div>
          <div className="capacity-chart">
            {data.team_capacity.map((team) => (
              <div key={team.id} className="capacity-row">
                <span className="chart-club">
                  <i style={{ background: team.accent_color }}>
                    {team.local_name[0]}
                    {team.team_name[0]}
                  </i>
                  <b>{team.display_name}</b>
                </span>
                <div className="horizontal-bar">
                  <i
                    style={{
                      width: `${(team.player_count / maxCapacity) * 100}%`,
                      background: team.accent_color,
                    }}
                  />
                </div>
                <strong>{team.player_count}</strong>
              </div>
            ))}
          </div>
        </article>
        <article className="admin-panel role-panel">
          <div className="admin-panel-heading">
            <div>
              <span>IDENTITY MIX</span>
              <h2>Account roles</h2>
              <p>Current permission distribution.</p>
            </div>
          </div>
          <div className="donut" style={{ background: roleGradient }}>
            <div>
              <strong>{data.stats.users}</strong>
              <span>accounts</span>
            </div>
          </div>
          <div className="role-legend">
            {data.user_roles.map((row, index) => (
              <span key={row.role}>
                <i className={`legend-${index}`} />
                <b>{row.role.toLowerCase()}</b>
                <em>{row.value}</em>
              </span>
            ))}
          </div>
        </article>
      </section>

      <section className="admin-grid equal">
        <article className="admin-panel">
          <div className="admin-panel-heading">
            <div>
              <span>PLAYER HEALTH</span>
              <h2>Registry status</h2>
            </div>
            <Link to="/control/players" className="text-link">
              Open registry
            </Link>
          </div>
          <div className="status-breakdown">
            {data.player_statuses.map((row) => (
              <div key={row.status}>
                <span>
                  <i className={`status-dot ${row.status.toLowerCase()}`} />
                  {row.status.toLowerCase()}
                </span>
                <strong>{row.value}</strong>
                <div>
                  <i
                    style={{
                      width: `${data.stats.players ? (row.value / data.stats.players) * 100 : 0}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </article>
        <article className="admin-panel audit-preview">
          <div className="admin-panel-heading">
            <div>
              <span>SECURITY & GOVERNANCE</span>
              <h2>Recent privileged activity</h2>
            </div>
            <Link to="/control/audit" className="text-link">
              Full audit trail
            </Link>
          </div>
          <div className="activity-list">
            {data.recent_audit.slice(0, 5).map((event) => (
              <div key={event.id}>
                <span className="activity-icon">
                  <FiActivity />
                </span>
                <span>
                  <b>{event.action.replaceAll('_', ' ').toLowerCase()}</b>
                  <small>
                    {event.actor_name} · {event.entity_type} #{event.entity_id || '—'}
                  </small>
                </span>
                <time>
                  {new Date(event.created_at).toLocaleTimeString('en-AU', {
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </time>
              </div>
            ))}
          </div>
        </article>
      </section>
    </div>
  )
}
