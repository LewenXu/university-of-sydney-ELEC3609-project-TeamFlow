import axios from 'axios'


const api = axios.create({
  baseURL: '/api',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: { Accept: 'application/json' },
})

let refreshPromise = null

export async function ensureCsrf(signal) {
  await api.get('/csrf/', { signal })
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const path = original?.url || ''

    const canRefresh =
      error.response?.status === 401 &&
      original &&
      !original._retried &&
      !path.includes('/auth/login/') &&
      !path.includes('/auth/register/') &&
      !path.includes('/auth/logout/') &&
      !path.includes('/auth/token/refresh/')

    if (!canRefresh) throw error

    original._retried = true

    refreshPromise ||= api.post('/auth/token/refresh/').finally(() => {
      refreshPromise = null
    })

    await refreshPromise
    return api(original)
  },
)

export function errorMessage(
  error,
  fallback = 'Something went wrong. Please try again.',
) {
  const data = error?.response?.data

  if (typeof data?.detail === 'string') return data.detail

  if (typeof data === 'object' && data) {
    const first = Object.values(data).flat()[0]
    if (first) return String(first)
  }

  return fallback
}

export function isCanceled(error) {
  return (
    error?.code === 'ERR_CANCELED'
    || error?.name === 'CanceledError'
  )
}

export default api
