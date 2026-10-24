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

test('audit page CSV quotes content and neutralizes formula-like actor text', async ({ page }) => {
  await adminLogin(page)
  await page.route('**/api/admin/audit/**', (route) => route.fulfill({ json: {
    results: [
      { id: 1, created_at: '2026-10-24T00:00:00Z', actor_name: '=SUM(1,2)', action: 'ADMIN_PLAYER_UPDATE', entity_type: 'PLAYER', entity_id: '1', ip_address: '127.0.0.1', details: {} },
      { id: 2, created_at: '2026-10-24T00:00:00Z', actor_name: 'Chen, "Tingrui"', action: 'ADMIN_PLAYER_UPDATE', entity_type: 'PLAYER', entity_id: '2', ip_address: null, details: {} },
    ], count: 2, page: 1, total_pages: 1,
  } }))
  await page.goto('/control/audit')
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export page CSV' }).click()
  const download = await downloading
  expect(download.suggestedFilename()).toBe('teamflow-audit-page-1.csv')
  const content = await readFile(await download.path(), 'utf8')
  expect(content).toContain('"\'=SUM(1,2)"')
  expect(content).toContain('"Chen, ""Tingrui"""')
  expect(content).toContain('"Timestamp","Actor","Action","Entity","Entity ID","IP address"\r\n')
})
