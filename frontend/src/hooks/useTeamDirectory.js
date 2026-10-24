import { useCallback, useEffect, useState } from 'react'
import api, { errorMessage, isCanceled } from '../api/client.js'

export default function useTeamDirectory(query) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState({ query: null, revision: -1, teams: null, error: '' })

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(
      async () => {
        try {
          const { data } = await api.get('/teams/', {
            params: { q: query },
            signal: controller.signal,
          })
          if (!controller.signal.aborted) {
            setResult({ query, revision, teams: data, error: '' })
          }
        } catch (error) {
          if (!controller.signal.aborted && !isCanceled(error)) {
            setResult((current) => ({
              query,
              revision,
              // A refresh can retain this query's results; a new search cannot.
              teams: current.query === query ? current.teams : null,
              error: errorMessage(error, 'Teams could not be loaded.'),
            }))
          }
        }
      },
      query ? 220 : 0,
    )

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query, revision])

  const refresh = useCallback(() => setRevision((current) => current + 1), [])
  const settled = result.query === query && result.revision === revision
  return {
    teams: result.query === query ? result.teams : null,
    loading: !settled,
    error: settled ? result.error : '',
    refresh,
  }
}
