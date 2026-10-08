import { useEffect, useState } from 'react'

export default function App() {
  const [apiStatus, setApiStatus] = useState('checking')

  useEffect(() => {
    const controller = new AbortController()

    fetch('/api/health/', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error('API request failed')
        }
        return response.json()
      })
      .then((data) => {
        setApiStatus(data.status === 'ok' ? 'online' : 'error')
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          setApiStatus('offline')
        }
      })

    return () => controller.abort()
  }, [])

  return (
    <main className="shell">
      <div className="panel">
        <p className="eyebrow">ELEC3609 / TEAMFLOW</p>
        <h1>Welcome to TeamFlow</h1>
        <p className="description">
          TeamFlow full-stack project foundation.
        </p>

        <div className="status" aria-live="polite">
          Django API: <strong>{apiStatus}</strong>
        </div>

        <p className="hint">
          This is the initial React application.
          Team and user features will be added in separate branches.
        </p>
      </div>
    </main>
  )
}