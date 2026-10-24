import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import api, { ensureCsrf, isCanceled } from '../api/client.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [sessionError, setSessionError] = useState('')
  const identityRevision = useRef(0)
  const activeRefresh = useRef(null)

  const updateUser = useCallback((data) => {
    // A completed login, logout or profile save takes precedence over an
    // older session check that may still be in flight.
    identityRevision.current += 1
    activeRefresh.current?.abort()
    activeRefresh.current = null
    setUser(data)
    setSessionError('')
    setLoading(false)
  }, [])

  const refreshUser = useCallback(async () => {
    activeRefresh.current?.abort()
    const controller = new AbortController()
    const revision = ++identityRevision.current
    activeRefresh.current = controller
    setLoading(true)
    setSessionError('')

    try {
      // Bootstrap CSRF before a possible cookie-token refresh, including
      // when retrying after a failed initial connection.
      await ensureCsrf(controller.signal)
      const { data } = await api.get('/auth/me/', { signal: controller.signal })
      if (revision !== identityRevision.current || controller.signal.aborted) return null
      setUser(data)
      return data
    } catch (error) {
      if (isCanceled(error) || revision !== identityRevision.current) return null
      if (error.response?.status === 401) {
        setUser(null)
      } else {
        setSessionError(
          'We could not verify your session. Please check your connection and try again.',
        )
      }
      return null
    } finally {
      if (revision === identityRevision.current) {
        activeRefresh.current = null
        setLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    refreshUser()
    return () => {
      identityRevision.current += 1
      activeRefresh.current?.abort()
      activeRefresh.current = null
    }
  }, [refreshUser])

  const login = useCallback(
    async (identifier, password, admin = false) => {
      await ensureCsrf()
      const endpoint = admin ? '/admin/auth/login/' : '/auth/login/'
      const { data } = await api.post(endpoint, { identifier, password })
      updateUser(data)
      return data
    },
    [updateUser],
  )

  const register = useCallback(
    async (payload) => {
      await ensureCsrf()
      const { data } = await api.post('/auth/register/', payload)
      updateUser(data)
      return data
    },
    [updateUser],
  )

  const logout = useCallback(async () => {
    const response = await api.post('/auth/logout/', null, {
      timeout: 10000,
    })

    if (response.status !== 205) {
      throw new Error('The server did not confirm sign-out.')
    }

    updateUser(null)
  }, [updateUser])

  const value = useMemo(
    () => ({ user, loading, sessionError, login, register, logout, refreshUser, updateUser }),
    [user, loading, sessionError, login, register, logout, refreshUser, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used within AuthProvider')
  return value
}
