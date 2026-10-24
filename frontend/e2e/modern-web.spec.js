import { expect, test } from '@playwright/test'

const club = (id, team_name) => ({
  id, team_name, local_name: 'Sydney', slug: team_name.toLowerCase(),
  description: `${team_name} club`, status: 'ACTIVE', accent_color: '#2563eb',
  player_count: 5, active_count: 5, founded_year: 2000, is_favourite: false,
})
const eels = club(1, 'Eels')
const sharks = club(2, 'Sharks')
const results = page => page.getByRole('region', { name: 'Club search results' })

async function mockDirectory(page, handler) {
  await page.route('**/api/teams/?*', handler)
  await page.goto('/teams')
  await expect(page.getByRole('heading', { name: /Find your club/i })).toBeVisible()
}

test('pages load on demand and a delayed module keeps public navigation visible', async ({ page }) => {
  const modules = []
  page.on('request', request => {
    const path = new URL(request.url()).pathname
    if (path.includes('/src/pages/')) modules.push(path)
  })
  let release
  const gate = new Promise(resolve => { release = resolve })
  await page.route('**/src/pages/public/ExploreTeams.jsx*', async route => {
    await gate
    await route.continue()
  })
  try {
    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Every club/i })).toBeVisible()
    expect(modules.some(path => /\/pages\/(admin|manager)\//.test(path))).toBe(false)
    expect(modules.some(path => path.includes('/ExploreTeams.jsx'))).toBe(false)
    await page.getByRole('link', { name: 'Explore the league', exact: true }).click()
    await expect(page.getByText('Opening page', { exact: true })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Sign in', exact: true })).toBeVisible()
    release()
    await expect(page.getByRole('heading', { name: /Find your club/i })).toBeVisible()
    expect(modules.some(path => path.includes('/ExploreTeams.jsx'))).toBe(true)
  } finally {
    release()
  }
})

test('failed page modules show a recoverable error and reload successfully', async ({ page }) => {
  await page.route('**/src/pages/public/ExploreTeams.jsx*', route => route.abort('failed'))
  await page.goto('/teams')
  await expect(page.getByRole('alert')).toContainText('An unexpected display error occurred.')
  await page.unroute('**/src/pages/public/ExploreTeams.jsx*')
  await page.getByRole('button', { name: 'Try again', exact: true }).click()
  await expect(page.getByRole('heading', { name: /Find your club/i })).toBeVisible()
})

test('anonymous access is redirected before protected page modules are loaded', async ({ page }) => {
  const protectedModules = []
  page.on('request', request => {
    const path = new URL(request.url()).pathname
    if (/\/src\/pages\/(admin|manager)\//.test(path) && !path.includes('AdminLogin.jsx')) protectedModules.push(path)
  })
  await page.goto('/control/teams')
  await expect(page.getByRole('button', { name: /Enter control centre/i })).toBeVisible()
  await page.goto('/manager/roster')
  await expect(page.getByRole('button', { name: /Sign in securely/i })).toBeVisible()
  expect(protectedModules).toEqual([])
})

test('rapid typing requests only the final search term', async ({ page }) => {
  const queries = []
  await mockDirectory(page, route => {
    const query = new URL(route.request().url()).searchParams.get('q')
    queries.push(query)
    return route.fulfill({ json: query ? [eels] : [eels, sharks] })
  })
  await expect(results(page).getByRole('heading', { name: 'Sharks', exact: true })).toBeVisible()
  const before = queries.length
  await page.getByLabel('Search clubs', { exact: true }).pressSequentially('Eels', { delay: 30 })
  await expect(results(page).getByText('1 teams found', { exact: true })).toBeVisible()
  expect(queries.slice(before)).toEqual(['Eels'])
})

test('a new query hides old results while waiting and ignores a late previous response', async ({ page }) => {
  let release
  let slowStarted = false
  const gate = new Promise(resolve => { release = resolve })
  await mockDirectory(page, async route => {
    const query = new URL(route.request().url()).searchParams.get('q')
    if (query === 'Eels') {
      slowStarted = true
      await gate
      return route.fulfill({ json: [eels] })
    }
    return route.fulfill({ json: query ? [sharks] : [eels, sharks] })
  })
  try {
    await expect(results(page).getByText('2 teams found', { exact: true })).toBeVisible()
    await page.getByLabel('Search clubs', { exact: true }).fill('Eels')
    await expect(results(page).getByRole('heading', { name: 'Sharks', exact: true })).toHaveCount(0)
    await expect(results(page).getByRole('status')).toContainText('Searching clubs')
    await expect.poll(() => slowStarted).toBe(true)
    await page.getByLabel('Search clubs', { exact: true }).fill('Sharks')
    await expect(results(page).getByRole('heading', { name: 'Sharks', exact: true })).toBeVisible()
    release()
    // A subsequent read confirms the UI still belongs to the current query.
    await page.getByRole('button', { name: 'Refresh live rosters', exact: true }).click()
    await expect(results(page)).toHaveAttribute('aria-busy', 'false')
    await expect(results(page).getByRole('heading', { name: 'Eels', exact: true })).toHaveCount(0)
    await expect(results(page).getByRole('heading', { name: 'Results for “Sharks”', exact: true })).toBeVisible()
  } finally {
    release()
  }
})

for (const failure of ['server', 'network']) {
  test(`a failed new search has a retry and never claims there are no matches: ${failure}`, async ({ page }) => {
    let unavailable = true
    await mockDirectory(page, route => {
      const query = new URL(route.request().url()).searchParams.get('q')
      if (query && unavailable) {
        return failure === 'network'
          ? route.abort('failed')
          : route.fulfill({ status: 503, json: { detail: 'Search temporarily unavailable.' } })
      }
      return route.fulfill({ json: query ? [eels] : [eels, sharks] })
    })
    await expect(results(page).getByText('2 teams found', { exact: true })).toBeVisible()
    await page.getByLabel('Search clubs', { exact: true }).fill('Eels')
    await expect(results(page).getByRole('alert')).toBeVisible()
    await expect(results(page).getByText('Results unavailable', { exact: true })).toBeVisible()
    await expect(results(page).getByText('No clubs match that search', { exact: true })).toHaveCount(0)
    await expect(results(page).locator('.team-card')).toHaveCount(0)
    unavailable = false
    await results(page).getByRole('button', { name: 'Try again', exact: true }).click()
    await expect(results(page).getByRole('heading', { name: 'Eels', exact: true })).toBeVisible()
  })
}

test('failed roster refresh retains matching results and retries without navigation', async ({ page }) => {
  let phase = 'initial'
  let navigations = 0
  page.on('framenavigated', frame => { if (frame === page.mainFrame()) navigations += 1 })
  await mockDirectory(page, route => phase === 'failed'
    ? route.fulfill({ status: 503, json: { detail: 'Refresh unavailable.' } })
    : route.fulfill({ json: [{ ...eels, player_count: phase === 'initial' ? 5 : 8 }] }))
  await expect(results(page).getByText('5 players', { exact: true })).toBeVisible()
  const before = navigations
  phase = 'failed'
  await page.getByRole('button', { name: 'Refresh live rosters', exact: true }).click()
  await expect(results(page).getByRole('alert')).toContainText('Displayed data may be out of date.')
  await expect(results(page).getByText('5 players', { exact: true })).toBeVisible()
  phase = 'recovered'
  await results(page).getByRole('button', { name: 'Refresh data', exact: true }).click()
  await expect(results(page).getByText('8 players', { exact: true })).toBeVisible()
  await expect(results(page).getByRole('alert')).toHaveCount(0)
  expect(navigations).toBe(before)
})

test('an empty successful search can be cleared to restore all clubs', async ({ page }) => {
  await mockDirectory(page, route => route.fulfill({ json: new URL(route.request().url()).searchParams.get('q') ? [] : [eels, sharks] }))
  await expect(results(page).getByText('2 teams found', { exact: true })).toBeVisible()
  await page.getByLabel('Search clubs', { exact: true }).fill('Missing')
  await expect(results(page).getByText('No clubs match that search', { exact: true })).toBeVisible()
  await results(page).getByRole('button', { name: 'Clear search', exact: true }).click()
  await expect(page.getByLabel('Search clubs', { exact: true })).toHaveValue('')
  await expect(results(page).locator('.team-card')).toHaveCount(2)
})
