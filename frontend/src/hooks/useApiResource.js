import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage, isCanceled } from '../api/client.js'


export default function useApiResource(request, fallbackMessage) {
  const activeRequest = useRef(null)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    activeRequest.current?.abort()
    const controller = new AbortController()
    activeRequest.current = controller
    setLoading(true)
    setError('')

    try {
      const payload = await request(controller.signal)
      if (!controller.signal.aborted) setData(payload)
    } catch (err) {
      if (!isCanceled(err) && !controller.signal.aborted) {
        setData(null)
        setError(errorMessage(err, fallbackMessage))
      }
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null
        setLoading(false)
      }
    }
  }, [fallbackMessage, request])

  useEffect(() => {
    load()
    return () => {
      activeRequest.current?.abort()
      activeRequest.current = null
    }
  }, [load])

  return { data, error, loading, retry: load, setData }
}
