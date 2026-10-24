import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'


async function adminLogin(page) {
  await page.request.get('/api/csrf/')
  const response = await page.request.post('/api/admin/auth/login/', {
    data: { identifier: 'admin@teamflow.demo', password: 'Admin@12345' },
  })
  expect(response.ok()).toBeTruthy()
  return (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value
}

test('player registration, filtering and editing include teams beyond the first 100', async ({ page }) => {
  test.setTimeout(90_000)
  const csrf = await adminLogin(page)
  const headers = { 'X-CSRFToken': csrf || '' }
  const suffix = `${Date.now()}`
  const teams = []
  let playerId
  try {
    for (let index = 0; index < 101; index += 1) {
      const response = await page.request.post('/api/admin/teams/', {
        headers,
        data: { local_name: `ZZ Pagination ${suffix}`, team_name: `Team ${String(index).padStart(3, '0')}`, status: 'ACTIVE', accent_color: '#123abc' },
      })
      expect(response.status()).toBe(201)
      teams.push(await response.json())
    }
    const target = teams.at(-1)
    const firstPage = await (await page.request.get('/api/admin/teams/?page_size=100')).json()
    expect(firstPage.results.some((team) => team.id === target.id)).toBe(false)
    let teamReads = 0
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === '/api/admin/teams/' && request.method() === 'GET') teamReads += 1
    })
    await page.goto('/control/players')
    await page.getByRole('button', { name: 'Register player', exact: true }).click()
    const modal = page.getByRole('dialog', { name: 'Register player' })
    await expect(modal.getByRole('combobox', { name: 'Team', exact: true }).locator(`option[value="${target.id}"]`)).toHaveText(target.display_name)
    await modal.getByLabel('First name').fill('Pagination')
    await modal.getByLabel('Last name').fill(suffix)
    await modal.getByRole('combobox', { name: 'Team', exact: true }).selectOption(String(target.id))
    await modal.getByRole('button', { name: 'Register player', exact: true }).click()
    await expect(modal).toHaveCount(0)
    const players = await (await page.request.get(`/api/admin/players/?q=${suffix}`)).json()
    const player = players.results.find((row) => row.last_name === suffix)
    playerId = player.id
    expect(player.team).toBe(target.id)

    const readsBeforeFilter = teamReads
    await page.getByRole('combobox', { name: 'Filter players by team' }).selectOption(String(target.id))
    await page.getByRole('button', { name: `Edit Pagination ${suffix}`, exact: true }).click()
    await expect(page.getByRole('dialog', { name: 'Edit player' }).getByRole('combobox', { name: 'Team', exact: true })).toHaveValue(String(target.id))
    expect(teamReads).toBe(readsBeforeFilter)
    await page.getByRole('button', { name: 'Cancel', exact: true }).click()
    await page.reload()
    await page.getByRole('combobox', { name: 'Filter players by team' }).selectOption(String(target.id))
    await page.getByRole('button', { name: `Edit Pagination ${suffix}`, exact: true }).click()
    await expect(page.getByRole('dialog', { name: 'Edit player' }).getByRole('combobox', { name: 'Team', exact: true })).toHaveValue(String(target.id))
  } finally {
    if (playerId) expect((await page.request.delete(`/api/admin/players/${playerId}/`, { headers })).status()).toBe(204)
    for (const team of teams) expect((await page.request.delete(`/api/admin/teams/${team.id}/`, { headers })).status()).toBe(204)
  }
})

test('failure on a later team page shows a retry instead of incomplete options', async ({ page }) => {
  await adminLogin(page)
  let unavailable = true
  await page.route('**/api/admin/teams/**', async (route) => {
    const pageNumber = Number(new URL(route.request().url()).searchParams.get('page') || 1)
    if (pageNumber === 2 && unavailable) {
      await route.fulfill({ status: 503, json: { detail: 'Later team page unavailable.' } })
      return
    }
    const results = pageNumber === 1
      ? Array.from({ length: 100 }, (_, index) => ({ id: index + 1, display_name: `Choice ${index + 1}` }))
      : [{ id: 101, display_name: 'Last team option' }]
    await route.fulfill({ json: { results, count: 101, page: pageNumber, total_pages: 2, has_next: pageNumber === 1 } })
  })
  await page.goto('/control/players')
  await expect(page.getByRole('alert')).toContainText('Later team page unavailable.')
  await expect(page.getByRole('button', { name: 'Register player', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('alert')).toContainText('Later team page unavailable.')
  unavailable = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await page.getByRole('button', { name: 'Register player', exact: true }).click()
  await expect(page.getByRole('dialog').getByRole('combobox', { name: 'Team', exact: true }).locator('option[value="101"]')).toHaveText('Last team option')
})

test('audit export downloads every real record and details despite list filters', async ({ page }) => {
  const csrf = await adminLogin(page)
  const headers = { 'X-CSRFToken': csrf || '' }
  for (let index = 0; index < 22; index += 1) {
    const created = await page.request.post('/api/admin/teams/', {
      headers, data: { local_name: 'CSV 中文', team_name: `Export ${index}`, status: 'ACTIVE', accent_color: '#123abc' },
    })
    expect(created.status()).toBe(201)
    const team = await created.json()
    expect((await page.request.delete(`/api/admin/teams/${team.id}/`, { headers })).status()).toBe(204)
  }
  const listing = await (await page.request.get('/api/admin/audit/?page_size=100')).json()
  expect(listing.count).toBeGreaterThan(20)
  await page.goto('/control/audit')
  await page.getByRole('textbox', { name: 'Search audit log' }).fill('no-matching-audit-record')
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
  await expect(page.getByText('0 records', { exact: true })).toBeVisible()
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV', exact: true }).click()
  const download = await downloading
  expect(download.suggestedFilename()).toBe('teamflow-audit-all.csv')
  const content = await readFile(await download.path(), 'utf8')
  expect(content.startsWith('\ufeff')).toBe(true)
  expect(content).toContain('"Timestamp","Actor","Action","Entity","Entity ID","Details","IP address"\r\n')
  expect(content.split('\r\n').filter(Boolean).length).toBe(listing.count + 1)
  const withDetails = listing.results.find((event) => Object.keys(event.details).length > 0)
  expect(withDetails).toBeTruthy()
  expect(content).toContain(JSON.stringify(withDetails.details).replaceAll('"', '""'))
  await page.screenshot({ path: 'test-results-chrome/audit-export-all.png', fullPage: true })
})

test('audit export failure offers retry and disables duplicate downloads while busy', async ({ page }) => {
  await adminLogin(page)
  let attempts = 0
  let release
  await page.route('**/api/admin/audit/export/**', async (route) => {
    attempts += 1
    if (attempts === 1) {
      await route.fulfill({ status: 503, body: 'Unavailable' })
    } else {
      await new Promise((resolve) => { release = resolve })
      await route.fulfill({ contentType: 'text/csv', body: '"Details"\r\n"{}"\r\n' })
    }
  })
  await page.goto('/control/audit')
  let downloads = 0
  page.on('download', () => { downloads += 1 })
  await page.getByRole('button', { name: 'Export CSV', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('could not be exported')
  expect(downloads).toBe(0)
  await page.getByRole('button', { name: 'Export CSV', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Exporting CSV…' })).toBeDisabled()
  await expect.poll(() => Boolean(release)).toBe(true)
  expect(attempts).toBe(2)
  const downloading = page.waitForEvent('download')
  release()
  await downloading
  await expect(page.getByRole('button', { name: 'Export CSV', exact: true })).toBeEnabled()
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('audit details show before and after values and exports follow selected scope', async ({ page }) => {
  const csrf = await adminLogin(page)
  const headers = { 'X-CSRFToken': csrf || '' }
  const created = await page.request.post('/api/admin/teams/', {
    headers, data: { local_name: 'Audit details', team_name: 'Before', status: 'ACTIVE', accent_color: '#123abc' },
  })
  expect(created.status()).toBe(201)
  const team = await created.json()
  expect((await page.request.patch(`/api/admin/teams/${team.id}/`, {
    headers, data: { team_name: 'After' },
  })).status()).toBe(200)
  await page.goto('/control/audit')
  const changeRow = page.getByRole('row').filter({ hasText: 'ADMIN_TEAM_UPDATE' }).filter({ hasText: `#${team.id}` })
  const detailCell = changeRow.locator('.json-details')
  await expect(detailCell).toHaveText(JSON.stringify({ changes: { team_name: { before: 'Before', after: 'After' } } }))
  await expect(detailCell).toHaveCSS('text-overflow', 'ellipsis')
  await expect(detailCell).toHaveCSS('white-space', 'nowrap')
  expect(await detailCell.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true)
  await page.getByRole('textbox', { name: 'Search audit log' }).fill(String(team.id))
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
  await expect(page.getByRole('textbox', { name: 'Search audit log' })).toHaveValue(String(team.id))
  await page.getByLabel('Filter audit action').selectOption('ADMIN')
  for (const scope of ['filtered', 'page']) {
    await page.getByLabel('Export scope').selectOption(scope)
    const requesting = page.waitForRequest((request) => new URL(request.url()).pathname === '/api/admin/audit/export/')
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Export CSV', exact: true }).click()
    const request = await requesting
    const params = new URL(request.url()).searchParams
    expect(params.get('scope')).toBe(scope)
    expect(params.get('q')).toBe(String(team.id))
    expect(params.get('action')).toBe('ADMIN')
    const download = await downloading
    expect(download.suggestedFilename()).toBe(`teamflow-audit-${scope}.csv`)
    expect(await readFile(await download.path(), 'utf8')).toContain('Before')
  }
  await page.screenshot({ path: 'test-results-chrome/audit-details-scopes.png', fullPage: true })
  expect((await page.request.delete(`/api/admin/teams/${team.id}/`, { headers })).status()).toBe(204)
})
