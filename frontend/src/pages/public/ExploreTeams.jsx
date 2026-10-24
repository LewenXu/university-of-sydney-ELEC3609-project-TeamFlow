import { useState } from 'react'
import { FiRefreshCw, FiSearch, FiX } from 'react-icons/fi'
import EmptyState from '../../components/EmptyState.jsx'
import LoadError from '../../components/LoadError.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import useTeamDirectory from '../../hooks/useTeamDirectory.js'
import PageLoader from '../../components/PageLoader.jsx'
import TeamCard from '../../components/TeamCard.jsx'

export default function ExploreTeams() {
  const [query, setQuery] = useState('')
  const { teams, loading, error, refresh } = useTeamDirectory(query)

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
      <section
        className="section-wrap directory-results"
        aria-label="Club search results"
        aria-busy={loading}
      >
        <div className="results-toolbar">
          <div>
            <h2>{query ? `Results for “${query}”` : 'All active clubs'}</h2>
            <span aria-live="polite">
              {loading
                ? 'Searching clubs…'
                : teams
                  ? `${teams.length} teams found`
                  : 'Results unavailable'}
            </span>
          </div>
          <button className="button subtle" type="button" onClick={refresh} disabled={loading}>
            <FiRefreshCw /> Refresh live rosters
          </button>
        </div>
        <RefreshError message={teams ? error : ''} onRetry={refresh} loading={loading} />
        {teams === null ? (
          error ? (
            <LoadError message={error} onRetry={refresh} />
          ) : (
            <PageLoader label="Searching clubs" />
          )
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
