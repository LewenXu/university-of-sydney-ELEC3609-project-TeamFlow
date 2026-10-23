import { expect, test } from '@playwright/test'


const accounts = [
  { role: 'supporter', identifier: 'fan@teamflow.demo', password: 'Fan@12345', path: '/dashboard', heading: /Good to see you,/ },
  { role: 'manager', identifier: '12345', password: 'Manager@123', path: '/manager', heading: /Welcome,/ },
  { role: 'administrator', identifier: 'admin@teamflow.demo', password: 'Admin@12345', path: '/control', heading: 'Operations overview' },
]

async function authenticate(page, account) {
  await page.request.get('/api/csrf/')
  const endpoint = account.role === 'administrator' ? '/api/admin/auth/login/' : '/api/auth/login/'
  const response = await page.request.post(endpoint, {
    data: { identifier: account.identifier, password: account.password },
  })
  expect(response.ok(), await response.text()).toBeTruthy()
  return response.json()
}

async function sessionFailure(route, failure) {
  if (failure === 'network') await route.abort('failed')
  else await route.fulfill({ status: 503, json: { detail: 'Temporary session service failure.' } })
}

for (const account of accounts) {
  for (const failure of ['network', 'server']) {
    test(`${account.role} session check retries after ${failure} failure without a login redirect`, async ({ page }) => {
      await authenticate(page, account)
      let unavailable = true
      let requests = 0
      await page.route('**/api/auth/me/', async (route) => {
        requests += 1
        if (unavailable) await sessionFailure(route, failure)
        else await route.continue()
      })

      await page.goto(account.path)
      const error = page.getByRole('alert').filter({ hasText: 'We could not verify your session.' })
      await expect(error).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`${account.path}/?$`))
      await expect(page.getByRole('heading', { name: account.heading })).toHaveCount(0)

      const beforeRetry = requests
      await error.getByRole('button', { name: 'Try again' }).click()
      await expect.poll(() => requests).toBeGreaterThan(beforeRetry)
      await expect(error).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`${account.path}/?$`))

      // Browser interception has not invalidated the real backend session.
      expect((await page.request.get('/api/auth/me/')).status()).toBe(200)
      unavailable = false
      await error.getByRole('button', { name: 'Try again' }).click()
      await expect(page.getByRole('heading', { name: account.heading })).toBeVisible()
      await expect(error).toHaveCount(0)
    })
  }

  test(`${account.role} confirmed expired session returns to the correct login`, async ({ page }) => {
    await authenticate(page, account)
    await page.route('**/api/auth/me/', (route) => route.fulfill({ status: 401, json: { detail: 'Expired.' } }))
    await page.route('**/api/auth/token/refresh/', (route) => route.fulfill({ status: 401, json: { detail: 'Expired refresh.' } }))
    await page.goto(account.path)
    const destination = account.role === 'administrator' ? '/control/login' : '/login'
    await expect(page).toHaveURL(new RegExp(`${destination}/?$`))
    await expect(page.getByRole('button', { name: account.role === 'administrator' ? /Enter control centre/ : /Sign in securely/ })).toBeVisible()
    await expect(page.getByText('We could not verify your session.')).toHaveCount(0)
  })
}

test('refresh service outage is retryable when an access token expires', async ({ page }) => {
  const account = accounts[0]
  await authenticate(page, account)
  let unavailable = true
  await page.route('**/api/auth/me/', (route) => unavailable
    ? route.fulfill({ status: 401, json: { detail: 'Access expired.' } }) : route.continue())
  await page.route('**/api/auth/token/refresh/', (route) => unavailable
    ? route.fulfill({ status: 503, json: { detail: 'Refresh temporarily unavailable.' } }) : route.continue())
  await page.goto('/dashboard')
  await expect(page.getByText('We could not verify your session.', { exact: false })).toBeVisible()
  await expect(page).toHaveURL(/\/dashboard$/)
  unavailable = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { name: account.heading })).toBeVisible()
})

test('session retry also recovers a failed CSRF bootstrap', async ({ page }) => {
  await authenticate(page, accounts[0])
  let unavailable = true
  await page.route('**/api/csrf/', (route) => unavailable
    ? route.fulfill({ status: 503, json: { detail: 'Bootstrap unavailable.' } }) : route.continue())
  await page.goto('/dashboard')
  await expect(page.getByText('We could not verify your session.', { exact: false })).toBeVisible()
  await expect(page).toHaveURL(/\/dashboard$/)
  unavailable = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { name: accounts[0].heading })).toBeVisible()
})

test('invalid access token recovers using the real backend refresh flow', async ({ page }) => {
  await authenticate(page, accounts[0])
  const access = (await page.context().cookies()).find((cookie) => cookie.name === 'access_token')
  expect(access).toBeDefined()
  await page.context().addCookies([{ ...access, value: 'invalid-access-for-recovery' }])
  const refreshed = page.waitForResponse((response) =>
    new URL(response.url()).pathname === '/api/auth/token/refresh/'
      && response.request().method() === 'POST')
  await page.goto('/dashboard')
  expect((await refreshed).status()).toBe(200)
  await expect(page.getByRole('heading', { name: accounts[0].heading })).toBeVisible()
  expect((await page.request.get('/api/auth/me/')).status()).toBe(200)
})

test('profile save updates identity from PATCH without another session GET', async ({ page }) => {
  const original = await authenticate(page, accounts[0])
  await page.goto('/profile')
  await expect(page.getByLabel('First name', { exact: true })).toBeVisible()
  let sessionReads = 0
  await page.route('**/api/auth/me/', async (route) => {
    if (route.request().method() === 'GET') {
      sessionReads += 1
      await route.fulfill({ status: 503, json: { detail: 'Read service unavailable.' } })
    } else await route.continue()
  })
  try {
    await page.getByLabel('First name', { exact: true }).fill('SessionProfile')
    await page.getByRole('button', { name: 'Save changes' }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'Profile changes saved.' })).toBeVisible()
    await expect(page).toHaveURL(/\/profile$/)
    const response = await page.request.get('/api/auth/me/')
    expect((await response.json()).first_name).toBe('SessionProfile')
    await page.getByRole('link', { name: 'Dashboard', exact: true }).first().click()
    await expect(page.getByRole('heading', { name: 'Good to see you, SessionProfile.' })).toBeVisible()
    expect(sessionReads).toBe(0)
  } finally {
    const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value
    const restored = await page.request.patch('/api/auth/me/', {
      data: { first_name: original.first_name }, headers: { 'X-CSRFToken': csrf || '' },
    })
    expect(restored.ok()).toBeTruthy()
  }
})

test('a delayed initial session response cannot overwrite a completed login', async ({ page }) => {
  let release
  const ready = new Promise((resolve) => { release = resolve })
  let started = false
  let finished = false
  await page.route('**/api/auth/me/', async (route) => {
    started = true
    await ready
    try {
      await route.fulfill({ status: 503, json: { detail: 'Old session check failed.' } })
    } finally {
      finished = true
    }
  })
  await page.goto('/login', { waitUntil: 'domcontentloaded' })
  await expect.poll(() => started).toBe(true)
  await page.getByPlaceholder(/you@example.com/).fill(accounts[0].identifier)
  await page.getByPlaceholder('Enter your password').fill(accounts[0].password)
  await page.getByRole('button', { name: /Sign in securely/ }).click()
  await expect(page.getByRole('heading', { name: accounts[0].heading })).toBeVisible()
  release()
  await expect.poll(() => finished).toBe(true)
  await expect(page.getByRole('heading', { name: accounts[0].heading })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Sign out', exact: true })).toBeVisible()
})
