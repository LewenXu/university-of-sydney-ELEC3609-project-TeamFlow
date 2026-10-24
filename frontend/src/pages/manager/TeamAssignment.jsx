import { useCallback, useState } from 'react'
import { FiArrowRight, FiCheck, FiRefreshCw, FiShield } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import EmptyState from '../../components/EmptyState.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function TeamAssignment() {
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const requestAssignments = useCallback(async (signal) => {
    const { data: payload } = await api.get('/manager/dashboard/', { signal })
    return payload
  }, [])
  const { data, error, refreshError, loading, retry, refresh } = useApiResource(
    requestAssignments,
    'Team assignments could not be loaded.',
  )
  const actionsDisabled = busy || loading || Boolean(refreshError)
  const action = async (payload) => {
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      const { data: response } = await api.post('/manager/team/', payload)
      setNotice({ type: 'success', text: response.message })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  if (error)
    return (
      <div className="manager-page">
        <LoadError message={error} onRetry={retry} />
      </div>
    )
  if (!data) return <PageLoader label="Loading team assignments" />
  const current = data.manager.team

  return (
    <div className="manager-page assignment-page">
      <header className="manager-page-header">
        <div>
          <span className="eyebrow">CLUB OWNERSHIP</span>
          <h1>Team assignment</h1>
          <p>One manager can own one team, and one team can have one manager.</p>
        </div>
      </header>
      {notice && (
        <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
          {notice.text}
        </InlineAlert>
      )}
      <RefreshError message={refreshError} onRetry={refresh} loading={loading} />
      <section className="assignment-current">
        <div>
          <span className="eyebrow">CURRENT APPOINTMENT</span>
          {current ? (
            <>
              <div className="assignment-club">
                <i style={{ background: current.accent_color }}>
                  {current.local_name[0]}
                  {current.team_name[0]}
                </i>
                <span>
                  <h2>{current.display_name}</h2>
                  <p>
                    {current.player_count} players · {current.active_count}/5 active lineup
                  </p>
                </span>
                <span className="status-pill active">
                  <FiCheck /> Assigned
                </span>
              </div>
              <p>{current.description}</p>
            </>
          ) : (
            <>
              <h2>No team assigned</h2>
              <p>Select an eligible club from the list below.</p>
            </>
          )}
        </div>
        {current && (
          <button
            className="button danger-soft"
            disabled={actionsDisabled}
            onClick={() =>
              window.confirm('Withdraw from this team? Its players remain intact.') &&
              action({ action: 'withdraw' })
            }
          >
            <FiRefreshCw /> Withdraw
          </button>
        )}
      </section>
      {!current && (
        <section className="assignment-list-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">AVAILABLE CLUBS</span>
              <h2>Open appointments</h2>
            </div>
            <span>{data.available_teams.length} eligible</span>
          </div>
          {data.available_teams.length ? (
            <div className="assignment-grid">
              {data.available_teams.map((team) => (
                <article key={team.id} style={{ '--club-accent': team.accent_color }}>
                  <div className="assignment-card-top">
                    <i>
                      {team.local_name[0]}
                      {team.team_name[0]}
                    </i>
                    <span className="status-pill">
                      <FiShield /> Unmanaged
                    </span>
                  </div>
                  <span className="eyebrow">{team.local_name}</span>
                  <h3>{team.team_name}</h3>
                  <p>{team.description}</p>
                  <div>
                    <span>{team.player_count} players</span>
                    <span>{team.active_count}/5 selected</span>
                  </div>
                  <button
                    className="button primary full"
                    disabled={actionsDisabled}
                    onClick={() => action({ action: 'assign', team_id: team.id })}
                  >
                    Accept appointment <FiArrowRight />
                  </button>
                </article>
              ))}
            </div>
          ) : (
            <EmptyState
              title="No appointments available"
              body="Every active club currently has a manager. Check back after league operations changes."
            />
          )}
        </section>
      )}
      <section className="assignment-policy">
        <FiShield />
        <div>
          <h3>One current appointment</h3>
          <p>
            {current
              ? 'Withdraw from your current appointment before choosing another club. Your players remain with their team.'
              : 'You can accept an appointment only at an active club without a manager.'}{' '}
            If your club becomes inactive or archived, your appointment ends automatically.
          </p>
        </div>
      </section>
    </div>
  )
}
