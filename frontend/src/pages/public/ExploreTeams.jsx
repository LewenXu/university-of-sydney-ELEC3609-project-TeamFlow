import { useEffect, useState } from 'react'
import { FiRefreshCw, FiSearch, FiX } from 'react-icons/fi'
import api, { errorMessage, isCanceled } from '../../api/client.js'
import EmptyState from '../../components/EmptyState.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import TeamCard from '../../components/TeamCard.jsx'

export default function ExploreTeams() {
  const [teams, setTeams] = useState([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      setLoading(true)
      setError('')
      try {
        const { data } = await api.get('/teams/', {
          params: { q: query },
          signal: controller.signal,
        })
        setTeams(data)
      } catch (err) {
        if (!isCanceled(err)) setError(errorMessage(err, 'Teams could not be loaded.'))
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }, 220)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query, revision])

  return (
    <div className="directory-page">
      <section className="directory-hero">
        <span className="eyebrow">TEAMFLOW CLUB DIRECTORY</span>
        <h1>
          Find your club.
          <br />
          <em>Follow their journey.</em>
        </h1>
        <p>Every active team, current roster and five-player lineup in one searchable view.</p>
        <label className="hero-search">
          <FiSearch />
          <input
            aria-label="Search clubs"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search club, suburb or story…"
            autoFocus
          />
          {query && (
            <button onClick={() => setQuery('')} aria-label="Clear search">
              <FiX />
            </button>
          )}
        </label>
      </section>
      <section className="section-wrap directory-results">
        <div className="results-toolbar">
          <div>
            <h2>{query ? `Results for “${query}”` : 'All active clubs'}</h2>
            <span>{teams.length} teams found</span>
          </div>
          <button
            className="button subtle"
            type="button"
            onClick={() => setRevision((value) => value + 1)}
            disabled={loading}
          >
            <FiRefreshCw /> Refresh live rosters
          </button>
        </div>
        {error && (
          <InlineAlert type="error" onClose={() => setError('')}>
            {error}
          </InlineAlert>
        )}
        {loading ? (
          <PageLoader label="Searching clubs" />
        ) : teams.length ? (
          <div className="team-grid wide">
            {teams.map((team) => (
              <TeamCard key={team.id} team={team} />
            ))}
          </div>
        ) : (
          <EmptyState
            title="No clubs match that search"
            body="Try a broader club name, suburb or keyword."
            action={
              <button className="button primary" onClick={() => setQuery('')}>
                Clear search
              </button>
            }
          />
        )}
      </section>
    </div>
  )
}
