import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage, isCanceled } from '../api/client.js'

export default function useApiResource(request, fallbackMessage) {
  const activeRequest = useRef(null)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [refreshError, setRefreshError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(
    async (preserveData = false) => {
      activeRequest.current?.abort()
      const controller = new AbortController()
      activeRequest.current = controller
      setLoading(true)
      setError('')
      setRefreshError('')

      try {
        const payload = await request(controller.signal)
        if (!controller.signal.aborted) {
          setData(payload)
          return true
        }
      } catch (err) {
        if (!isCanceled(err) && !controller.signal.aborted) {
          if (preserveData) {
            setRefreshError(errorMessage(err, fallbackMessage))
          } else {
            setData(null)
            setError(errorMessage(err, fallbackMessage))
          }
        }
      } finally {
        if (activeRequest.current === controller) {
          activeRequest.current = null
          setLoading(false)
        }
      }
      return false
    },
    [fallbackMessage, request],
  )

  // Event handlers deliberately discard click events instead of treating
  // them as refresh options or AbortSignals.
  const retry = useCallback(() => load(), [load])
  const refresh = useCallback(() => load(true), [load])

  useEffect(() => {
    load()
    return () => {
      activeRequest.current?.abort()
      activeRequest.current = null
    }
  }, [load])

  return { data, error, refreshError, loading, retry, refresh, setData }
}
