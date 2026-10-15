import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api, { ensureCsrf } from '../api/client.js'


const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const refreshUser = useCallback(async () => {
    try {
      const { data } = await api.get('/auth/me/')
      setUser(data)
      return data
    } catch {
      setUser(null)
      return null
    }
  }, [])

  useEffect(() => {
    Promise.allSettled([ensureCsrf(), refreshUser()]).finally(() => setLoading(false))
  }, [refreshUser])

  const login = useCallback(async (identifier, password, admin = false) => {
    await ensureCsrf()
    const endpoint = admin ? '/admin/auth/login/' : '/auth/login/'
    const { data } = await api.post(endpoint, { identifier, password })
    setUser(data)
    return data
  }, [])

  const register = useCallback(async (payload) => {
    await ensureCsrf()
    const { data } = await api.post('/auth/register/', payload)
    setUser(data)
    return data
  }, [])

  const logout = useCallback(async () => {
    const response = await api.post('/auth/logout/', null, {
      timeout: 10000,
    })

    if (response.status !== 205) {
      throw new Error('The server did not confirm sign-out.')
    }

    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout, refreshUser }),
    [user, loading, login, register, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used within AuthProvider')
  return value
}
