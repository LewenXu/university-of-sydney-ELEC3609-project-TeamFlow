import { useCallback } from 'react'
import { FiCloudRain, FiRefreshCw, FiThermometer, FiWind } from 'react-icons/fi'
import api from '../api/client.js'
import useApiResource from '../hooks/useApiResource.js'

export default function MatchdayWeather() {
  const requestWeather = useCallback(async (signal) => {
    const { data } = await api.get('/weather/', { signal })
    return data
  }, [])
  const {
    data: weather,
    error,
    refreshError,
    loading,
    refresh,
  } = useApiResource(requestWeather, 'Match-day weather is temporarily unavailable.')
  return (
    <section
      className="section-wrap weather-section"
      aria-labelledby="weather-title"
      aria-busy={loading}
    >
      <div className="weather-heading">
        <div>
          <span className="eyebrow">MATCH-DAY CONDITIONS</span>
          <h2 id="weather-title">Plan with live Sydney weather</h2>
          <p>
            Current conditions come from an external service and are cached so the league stays
            responsive during provider outages.
          </p>
        </div>
        {weather?.attribution && (
          <a href={weather.attribution.url} target="_blank" rel="noreferrer">
            {weather.attribution.label}
          </a>
        )}
      </div>
      {!weather && loading ? (
        <div className="weather-card loading" role="status">
          Loading current conditions…
        </div>
      ) : weather?.available ? (
        <div className="weather-card">
          <div className="weather-summary">
            <FiThermometer />
            <span>
              <strong>
                {weather.current.temperature_2m}
                {weather.units.temperature_2m}
              </strong>
              <small>
                Feels like {weather.current.apparent_temperature}
                {weather.units.apparent_temperature}
              </small>
            </span>
          </div>
          <div>
            <FiCloudRain />
            <span>
              <strong>
                {weather.current.precipitation} {weather.units.precipitation}
              </strong>
              <small>Current precipitation</small>
            </span>
          </div>
          <div>
            <FiWind />
            <span>
              <strong>
                {weather.current.wind_speed_10m} {weather.units.wind_speed_10m}
              </strong>
              <small>Wind speed</small>
            </span>
          </div>
          <div className="weather-source">
            <span>{weather.location}</span>
            {weather.observed_at && (
              <small>
                Observed{' '}
                <time dateTime={weather.observed_at}>
                  {new Date(weather.observed_at).toLocaleString('en-AU', {
                    timeZone: 'Australia/Sydney',
                    dateStyle: 'medium',
                    timeStyle: 'short',
                  })}
                </time>{' '}
                (Sydney time)
              </small>
            )}
            <small>
              {weather.stale
                ? 'Last known conditions · provider refresh pending'
                : refreshError
                  ? 'Refresh failed · showing previously loaded conditions'
                  : weather.cached
                    ? 'Cached current conditions'
                    : 'Fresh provider response'}
            </small>
            {(weather.stale || refreshError) && (
              <button type="button" className="button subtle" disabled={loading} onClick={refresh}>
                <FiRefreshCw /> {loading ? 'Retrying…' : 'Retry weather'}
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="weather-card unavailable" role="status">
          <div>
            <FiCloudRain />
            <span>
              <strong>Weather temporarily unavailable</strong>
              <small>
                {weather?.message || error || 'Match-day weather is temporarily unavailable.'}
              </small>
            </span>
          </div>
          <button
            type="button"
            className="button subtle"
            disabled={loading}
            onClick={() => refresh()}
          >
            <FiRefreshCw /> {loading ? 'Retrying…' : 'Retry weather'}
          </button>
        </div>
      )}
    </section>
  )
}
