import MatchdayWeather from '../../components/MatchdayWeather.jsx'
import { useCallback } from 'react'
import { FiArrowRight, FiCheckCircle, FiGlobe, FiShield, FiUsers, FiZap } from 'react-icons/fi'
import { Link } from 'react-router-dom'
import api from '../../api/client.js'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import TeamCard from '../../components/TeamCard.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function Home() {
  const requestHome = useCallback(async (signal) => {
    const { data: payload } = await api.get('/home/', { signal })
    return payload
  }, [])
  const { data, error, retry } = useApiResource(
    requestHome,
    'The league homepage could not be loaded.',
  )

  if (error)
    return (
      <div className="section-wrap">
        <LoadError message={error} onRetry={retry} />
      </div>
    )
  if (!data) return <PageLoader label="Bringing the league together" />

  return (
    <>
      <section className="hero">
        <div className="hero-noise" />
        <div className="hero-copy">
          <span className="hero-kicker">
            <i /> THE OPERATING SYSTEM FOR MODERN LEAGUES
          </span>
          <h1>
            Every club.
            <br />
            <em>One clear game plan.</em>
          </h1>
          <p>
            TeamFlow connects supporters, managers and league operators through one elegant,
            accountable platform.
          </p>
          <div className="hero-actions">
            <Link to="/teams" className="button light">
              Explore the league <FiArrowRight />
            </Link>
            <Link to="/register" className="button glass">
              Create supporter account
            </Link>
          </div>
          <div className="trust-row">
            <span>
              <FiCheckCircle /> Real-time rosters
            </span>
            <span>
              <FiCheckCircle /> Role-secured workspaces
            </span>
            <span>
              <FiCheckCircle /> Open XML services
            </span>
          </div>
        </div>
        <div className="hero-visual">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="hero-dashboard-card">
            <div className="mini-header">
              <span>League pulse</span>
              <small>
                <i /> LIVE
              </small>
            </div>
            <strong>{data.stats.active_lineup}</strong>
            <p>players in active lineups</p>
            <div className="mini-bars">
              {[72, 48, 94, 66, 82, 55, 88].map((height, index) => (
                <i key={index} style={{ height: `${height}%` }} />
              ))}
            </div>
            <div className="mini-stats">
              <span>
                <b>{data.stats.teams}</b> clubs
              </span>
              <span>
                <b>{data.stats.players}</b> players
              </span>
              <span>
                <b>{data.stats.supporters}</b> supporters
              </span>
            </div>
          </div>
          <div className="floating-chip chip-one">
            <FiShield />
            <span>
              <strong>5 / 5</strong> lineup ready
            </span>
          </div>
          <div className="floating-chip chip-two">
            <FiZap />
            <span>
              <strong>Instant</strong> roster updates
            </span>
          </div>
        </div>
      </section>

      <section className="metric-strip">
        <div>
          <strong>{data.stats.teams}</strong>
          <span>active clubs</span>
        </div>
        <div>
          <strong>{data.stats.players}</strong>
          <span>registered players</span>
        </div>
        <div>
          <strong>{data.stats.active_lineup}</strong>
          <span>active selections</span>
        </div>
        <div>
          <strong>Sydney</strong>
          <span>live match-day weather</span>
        </div>
      </section>

      <MatchdayWeather />

      <section className="section-wrap featured-section">
        <div className="section-heading split">
          <div>
            <span className="eyebrow">CLUB DIRECTORY</span>
            <h2>Meet the teams shaping the league</h2>
            <p>Explore live rosters, active lineups and the people behind every club.</p>
          </div>
          <Link to="/teams" className="text-link">
            View all teams <FiArrowRight />
          </Link>
        </div>
        <div className="team-grid">
          {data.featured_teams.map((team) => (
            <TeamCard key={team.id} team={team} />
          ))}
        </div>
      </section>

      <section className="section-wrap platform-story">
        <div className="story-visual">
          <span className="story-badge">CONNECTED BY DESIGN</span>
          <div className="connection-map">
            <div className="connection-node main">
              <span className="brand-mark">
                <i />
                <i />
                <i />
              </span>
              <b>TeamFlow</b>
            </div>
            <div className="connection-node node-a">
              <FiUsers />
              <b>Supporters</b>
            </div>
            <div className="connection-node node-b">
              <FiShield />
              <b>Managers</b>
            </div>
            <div className="connection-node node-c">
              <FiGlobe />
              <b>League ops</b>
            </div>
          </div>
        </div>
        <div className="story-copy">
          <span className="eyebrow">ONE SOURCE OF TRUTH</span>
          <h2>
            Less admin friction.
            <br />
            More time for the game.
          </h2>
          <p>
            Public discovery, manager workflows and privileged administration share one validated
            data model—without sharing permissions.
          </p>
          <ul>
            <li>
              <FiCheckCircle />
              <span>
                <strong>Supporter experience</strong>Follow teams and see live roster context.
              </span>
            </li>
            <li>
              <FiCheckCircle />
              <span>
                <strong>Manager workspace</strong>Sign players, control five active slots and manage
                your club appointment.
              </span>
            </li>
            <li>
              <FiCheckCircle />
              <span>
                <strong>Independent control panel</strong>Govern users, teams, announcements and
                every privileged action.
              </span>
            </li>
          </ul>
        </div>
      </section>

      <section className="section-wrap updates-section">
        <div className="section-heading">
          <span className="eyebrow">LEAGUE WIRE</span>
          <h2>Latest from operations</h2>
        </div>
        <div className="updates-grid">
          {data.announcements.map((item, index) => (
            <article key={item.id} className={index === 0 ? 'update-card featured' : 'update-card'}>
              <span>{index === 0 ? 'PLATFORM' : 'LEAGUE UPDATE'}</span>
              <h3>{item.title}</h3>
              <p>{item.body}</p>
              <small>
                {new Date(item.published_at).toLocaleDateString('en-AU', {
                  day: 'numeric',
                  month: 'long',
                  year: 'numeric',
                })}
              </small>
            </article>
          ))}
        </div>
      </section>

      <section className="cta-band">
        <div>
          <span>READY WHEN YOU ARE</span>
          <h2>Your league experience starts here.</h2>
          <p>Join supporters already following the clubs they care about.</p>
        </div>
        <Link to="/register" className="button light">
          Create free account <FiArrowRight />
        </Link>
      </section>
    </>
  )
}
