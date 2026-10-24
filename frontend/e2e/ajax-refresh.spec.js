import { expect, test } from '@playwright/test'


async function signIn(page, manager = false) {
  await page.request.get('/api/csrf/')
  const response = await page.request.post(manager ? '/api/auth/login/' : '/api/admin/auth/login/', {
    data: manager ? { identifier: '12345', password: 'Manager@123' }
      : { identifier: 'admin@teamflow.demo', password: 'Admin@12345' },
  })
  expect(response.ok()).toBeTruthy()
}

const resources = [
  { name: 'team', path: '/control/teams', endpoint: '/api/admin/teams/', open: 'Create team', dialog: 'Create team', submit: 'Create team', success: 'Team created successfully.', fields: (id) => ({ 'Local name': `AJAX ${id}`, 'Team name': 'Refresh' }) },
  { name: 'player', path: '/control/players', endpoint: '/api/admin/players/', open: 'Register player', dialog: 'Register player', submit: 'Register player', success: 'Player registered.', fields: (id) => ({ 'First name': 'Ajax', 'Last name': id }) },
  { name: 'account', path: '/control/users', endpoint: '/api/admin/users/', open: 'Create account', dialog: 'Create account', submit: 'Create account', success: 'User account created.', fields: (id) => ({ Username: `ajax-${id}`, Email: `ajax-${id}@example.com`, 'First name': 'Ajax', 'Last name': 'Refresh', Password: 'T9!vxQ27-phrase', 'Confirm password': 'T9!vxQ27-phrase' }) },
  { name: 'announcement', path: '/control/announcements', endpoint: '/api/admin/announcements/', open: 'New announcement', dialog: 'New announcement', submit: 'Save draft', success: 'Draft saved.', fields: (id) => ({ Headline: `AJAX ${id}`, Message: 'Saved announcement survives a read outage.' }) },
]

for (const resource of resources) {
  for (const failure of ['server', 'network']) {
    test(`${resource.name} save remains successful when refresh has a ${failure} failure`, async ({ page }) => {
      await signIn(page)
      let outage = false
      let reads = 0
      let writes = 0
      await page.route(`**${resource.endpoint}**`, async (route) => {
        if (new URL(route.request().url()).pathname !== resource.endpoint) return route.continue()
        if (route.request().method() === 'POST') writes += 1
        if (route.request().method() === 'GET') {
          reads += 1
          if (outage) {
            if (failure === 'network') await route.abort('failed')
            else await route.fulfill({ status: 503, json: { detail: 'List refresh unavailable.' } })
            return
          }
        }
        await route.continue()
      })
      await page.goto(resource.path)
      await page.getByRole('button', { name: resource.open, exact: true }).click()
      const modal = page.getByRole('dialog', { name: resource.dialog, exact: true })
      const suffix = `${Date.now()}${failure}`
      for (const [label, value] of Object.entries(resource.fields(suffix))) await modal.getByLabel(label, { exact: true }).fill(value)
      let navigations = 0
      page.on('framenavigated', (frame) => { if (frame === page.mainFrame()) navigations += 1 })
      outage = true
      await modal.getByRole('button', { name: resource.submit, exact: true }).click()
      await expect(modal).toHaveCount(0)
      await expect(page.getByRole('alert').filter({ hasText: resource.success })).toBeVisible()
      const warning = page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })
      await expect(warning).toBeVisible()
      await expect(page.getByRole('button', { name: resource.open, exact: true })).toBeDisabled()
      expect(writes).toBe(1)
      const before = reads
      await warning.getByRole('button', { name: 'Refresh data' }).click()
      await expect.poll(() => reads).toBeGreaterThan(before)
      await expect(warning).toBeVisible()
      await expect(page.getByText(resource.success, { exact: true })).toBeVisible()
      outage = false
      await warning.getByRole('button', { name: 'Refresh data' }).click()
      await expect(warning).toHaveCount(0)
      await expect(page.getByRole('button', { name: resource.open, exact: true })).toBeEnabled()
      expect(writes).toBe(1)
      expect(navigations).toBe(0)
    })
  }
}

for (const failure of ['server', 'network']) {
  test(`manager signing remains successful when roster refresh has a ${failure} failure`, async ({ page }) => {
    await signIn(page, true)
    let outage = false
    let writes = 0
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === '/api/manager/players/' && request.method() === 'POST') writes += 1
    })
    await page.route('**/api/manager/roster/', async (route) => {
      if (!outage) return route.continue()
      if (failure === 'network') await route.abort('failed')
      else await route.fulfill({ status: 503, json: { detail: 'Roster refresh unavailable.' } })
    })
    await page.goto('/manager/roster')
    await page.getByRole('button', { name: 'Sign player', exact: true }).click()
    const modal = page.getByRole('dialog', { name: 'Add player to waitlist' })
    const lastName = `Ajax${Date.now()}${failure}`
    await modal.getByLabel('First name').fill('Manager')
    await modal.getByLabel('Last name').fill(lastName)
    outage = true
    await modal.getByRole('button', { name: 'Sign player', exact: true }).click()
    await expect(modal).toHaveCount(0)
    await expect(page.getByText('Player signed and added to the waitlist.', { exact: true })).toBeVisible()
    const warning = page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })
    await expect(warning).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Roster & active five' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Sign player', exact: true })).toBeDisabled()
    await warning.getByRole('button', { name: 'Refresh data' }).click()
    await expect(warning).toBeVisible()
    outage = false
    await warning.getByRole('button', { name: 'Refresh data' }).click()
    await expect(warning).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Every signed player' })).toBeVisible()
    await expect(page.getByText(`Manager ${lastName}`, { exact: true }).first()).toBeVisible()
    expect(writes).toBe(1)
  })
}

test('team filters and pagination do not refetch manager options', async ({ page }) => {
  await signIn(page)
  let managerReads = 0
  let teamReads = 0
  page.on('request', (request) => {
    if (request.method() !== 'GET') return
    const path = new URL(request.url()).pathname
    if (path === '/api/admin/managers/') managerReads += 1
    if (path === '/api/admin/teams/') teamReads += 1
  })
  // Ensure two pages independently of fixture changes from other test files.
  await page.route('**/api/admin/teams/**', async (route) => {
    const pageNumber = Number(new URL(route.request().url()).searchParams.get('page') || 1)
    await route.fulfill({ json: {
      results: [{ id: pageNumber, local_name: 'AJAX', team_name: `Page ${pageNumber}`, display_name: `AJAX Page ${pageNumber}`, status: 'ACTIVE', manager: null, player_count: 0, active_count: 0, accent_color: '#123abc', slug: `ajax-page-${pageNumber}` }],
      count: 11, page: pageNumber, total_pages: 2,
    } })
  })
  await page.goto('/control/teams')
  await expect(page.getByText('AJAX Page 1', { exact: true })).toBeVisible()
  const initialManagers = managerReads
  const initialTeams = teamReads
  await page.getByRole('button', { name: 'Next page', exact: true }).click()
  await expect(page.getByText('AJAX Page 2', { exact: true })).toBeVisible()
  await page.getByLabel('Search teams').fill('AJAX')
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
  await expect(page.getByText('AJAX Page 1', { exact: true })).toBeVisible()
  expect(managerReads).toBe(initialManagers)
  expect(teamReads).toBeGreaterThan(initialTeams)
})

test('appointment changes refresh manager options and retry only the failed dependency', async ({ page }) => {
  await signIn(page)
  const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value
  const headers = { 'X-CSRFToken': csrf || '' }
  const managers = await (await page.request.get('/api/admin/managers/')).json()
  const manager = managers.find((row) => !row.team && row.user.is_active)
  expect(manager).toBeDefined()
  const suffix = `AjaxOptions${Date.now()}`
  const teams = []
  let managerUnavailable = false
  let managerReads = 0
  let teamReads = 0
  try {
    for (const name of ['First', 'Second']) {
      const response = await page.request.post('/api/admin/teams/', {
        headers, data: { local_name: suffix, team_name: name, accent_color: '#123abc', status: 'ACTIVE' },
      })
      expect(response.status()).toBe(201)
      teams.push(await response.json())
    }
    await page.route('**/api/admin/managers/', async (route) => {
      managerReads += 1
      if (managerUnavailable) await route.fulfill({ status: 503, json: { detail: 'Manager options unavailable.' } })
      else await route.continue()
    })
    await page.route('**/api/admin/teams/**', async (route) => {
      if (route.request().method() === 'GET') teamReads += 1
      await route.continue()
    })
    await page.route('**/api/admin/managers/*/assignment/', async (route) => {
      const response = await route.fetch()
      if (route.request().postDataJSON().action === 'assign') managerUnavailable = true
      await route.fulfill({ response })
    })
    await page.goto('/control/teams')
    await page.getByLabel('Search teams').fill(suffix)
    await page.getByRole('button', { name: 'Apply', exact: true }).click()
    await page.getByRole('button', { name: `Assign manager to ${teams[0].display_name}`, exact: true }).click()
    const modal = page.getByRole('dialog', { name: 'Assign manager', exact: true })
    await modal.getByRole('combobox', { name: 'Eligible manager', exact: true }).selectOption(String(manager.id))
    await modal.getByRole('button', { name: 'Assign manager', exact: true }).click()
    await expect(page.getByText('Manager assigned successfully.', { exact: true })).toBeVisible()
    const warning = page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })
    await expect(warning).toContainText('Manager options unavailable.')
    const beforeTeamRetry = teamReads
    const beforeManagerRetry = managerReads
    managerUnavailable = false
    await warning.getByRole('button', { name: 'Refresh data' }).click()
    await expect(warning).toHaveCount(0)
    await page.getByRole('button', { name: `Assign manager to ${teams[1].display_name}`, exact: true }).click()
    await expect(modal.getByRole('combobox', { name: 'Eligible manager', exact: true }).locator(`option[value="${manager.id}"]`)).toHaveCount(0)
    expect(teamReads).toBe(beforeTeamRetry)
    expect(managerReads).toBeGreaterThan(beforeManagerRetry)
    await modal.getByRole('button', { name: 'Cancel', exact: true }).click()
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: `Remove manager of ${teams[0].display_name}`, exact: true }).click()
    await expect(page.getByText('Manager assignment removed.', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: `Assign manager to ${teams[1].display_name}`, exact: true }).click()
    await expect(modal.getByRole('combobox', { name: 'Eligible manager', exact: true }).locator(`option[value="${manager.id}"]`)).toHaveCount(1)
  } finally {
    await page.request.post(`/api/admin/managers/${manager.id}/assignment/`, { headers, data: { action: 'withdraw' } })
    for (const team of teams) await page.request.delete(`/api/admin/teams/${team.id}/`, { headers })
  }
})

test('manager withdrawal remains confirmed when assignment refresh fails', async ({ page }) => {
  await signIn(page, true)
  const original = await (await page.request.get('/api/manager/dashboard/')).json()
  const originalTeam = original.manager.team
  expect(originalTeam).not.toBeNull()
  let outage = false
  let writes = 0
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === '/api/manager/team/' && request.method() === 'POST') writes += 1
  })
  await page.route('**/api/manager/dashboard/', (route) => outage
    ? route.fulfill({ status: 503, json: { detail: 'Assignment refresh unavailable.' } }) : route.continue())
  try {
    await page.goto('/manager/assignment')
    const withdraw = page.getByRole('button', { name: 'Withdraw', exact: true })
    await expect(withdraw).toBeEnabled()
    outage = true
    page.once('dialog', (dialog) => dialog.accept())
    await withdraw.click()
    await expect(page.getByText('You have withdrawn from the team.', { exact: true })).toBeVisible()
    const warning = page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })
    await expect(warning).toBeVisible()
    await expect(withdraw).toBeDisabled()
    expect((await (await page.request.get('/api/manager/dashboard/')).json()).manager.team).toBeNull()
    outage = false
    await warning.getByRole('button', { name: 'Refresh data' }).click()
    await expect(page.getByRole('heading', { name: 'No team assigned', exact: true })).toBeVisible()
    expect(writes).toBe(1)
  } finally {
    const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value
    const restored = await page.request.post('/api/manager/team/', {
      headers: { 'X-CSRFToken': csrf || '' }, data: { action: 'assign', team_id: originalTeam.id },
    })
    expect(restored.ok()).toBeTruthy()
  }
})
