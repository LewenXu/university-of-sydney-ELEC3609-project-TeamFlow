import { useCallback } from 'react'
import { FiArrowRight, FiCompass, FiHeart, FiSettings, FiShield, FiStar } from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api from '../../api/client.js'
import { useAuth } from '../../components/AuthContext.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import TeamCard from '../../components/TeamCard.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function UserDashboard() {
  const { user } = useAuth()
  const requestDashboard = useCallback(async (signal) => {
    const [favouritesResponse, homeResponse] = await Promise.all([
      api.get('/favourites/', { signal }),
      api.get('/home/', { signal }),
    ])
    return { favourites: favouritesResponse.data, summary: homeResponse.data }
  }, [])
  const { data, error, retry, setData } = useApiResource(
    requestDashboard,
    'Your dashboard could not be loaded.',
  )
  const favourites = data?.favourites
  const summary = data?.summary

  if (error) return <LoadError message={error} onRetry={retry} />
  if (!favourites || !summary) return <PageLoader label="Personalising your dashboard" />

  return (
    <div className="dashboard-page section-wrap">
      <section className="dashboard-welcome">
        <div>
          <span className="eyebrow">YOUR TEAMFLOW</span>
          <h1>Good to see you, {user.first_name || user.username}.</h1>
          <p>Everything you follow, one glance away.</p>
        </div>
        <div className="dashboard-actions">
          <Link className="button subtle" to="/profile">
            <FiSettings /> Profile settings
          </Link>
          {user.role === 'MANAGER' && (
            <Link className="button primary" to="/manager">
              <FiShield /> Manager workspace
            </Link>
          )}
        </div>
      </section>
      <section className="user-summary-grid">
        <article>
          <span>
            <FiHeart />
          </span>
          <div>
            <strong>{favourites.length}</strong>
            <p>followed clubs</p>
          </div>
        </article>
        <article>
          <span>
            <FiStar />
          </span>
          <div>
            <strong>{summary.stats.active_lineup}</strong>
            <p>active selections</p>
          </div>
        </article>
        <article>
          <span>
            <FiCompass />
          </span>
          <div>
            <strong>{summary.stats.teams}</strong>
            <p>clubs to discover</p>
          </div>
        </article>
      </section>
      <section className="dashboard-section">
        <div className="section-heading split">
          <div>
            <span className="eyebrow">FOLLOWING</span>
            <h2>Your clubs</h2>
            <p>
              All your saved clubs stay here, including inactive and archived clubs. You can remove
              any favourite.
            </p>
          </div>
          <Link className="text-link" to="/teams">
            Discover more <FiArrowRight />
          </Link>
        </div>
        {favourites.length ? (
          <div className="team-grid">
            {favourites.map((team) => (
              <TeamCard
                key={team.id}
                team={team}
                onFavouriteChange={(id, active) =>
                  !active &&
                  setData((current) => ({
                    ...current,
                    favourites: current.favourites.filter((row) => row.id !== id),
                  }))
                }
              />
            ))}
          </div>
        ) : (
          <EmptyState
            title="Your club list is waiting"
            body="Explore the league and tap the heart on any team you want to follow."
            action={
              <Link className="button primary" to="/teams">
                Explore teams
              </Link>
            }
          />
        )}
      </section>
      <section className="dashboard-discover">
        <div>
          <span className="eyebrow">WHAT'S NEXT</span>
          <h2>Stay closer to the competition.</h2>
          <p>Browse every active club, compare squad depth and follow new favourites.</p>
        </div>
        <Link to="/teams" className="button light">
          Explore league <FiArrowRight />
        </Link>
      </section>
    </div>
  )
}
