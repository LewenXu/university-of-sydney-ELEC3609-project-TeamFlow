import { expect, test } from '@playwright/test'

const password = 'Role-change!secret274'
async function loginAdmin(page) {
  await page.request.get('/api/csrf/')
  expect((await page.request.post('/api/admin/auth/login/', { data: { identifier: 'admin@teamflow.demo', password: 'Admin@12345' } })).ok()).toBeTruthy()
  const csrf = (await page.context().cookies()).find(cookie => cookie.name === 'csrftoken')?.value
  return { 'X-CSRFToken': csrf || '' }
}
async function createFan(page, headers) {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  const response = await page.request.post('/api/admin/users/', { headers, data: {
    username: `role${suffix}`, email: `role${suffix}@example.com`, first_name: 'Role', last_name: suffix,
    password, password_confirm: password, role: 'USER',
  } })
  expect(response.status()).toBe(201)
  return response.json()
}
async function edit(page, user) {
  await page.goto('/control/users')
  await page.getByLabel('Search accounts', { exact: true }).fill(user.email)
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
  await page.getByRole('button', { name: `Edit ${user.display_name}`, exact: true }).click()
  return page.getByRole('dialog', { name: 'Edit account', exact: true })
}
function managerId() { return 100000000 + Date.now() % 1000000000 }

test('admin switches supporter to manager and assigned manager back without losing club data', async ({ page, browser }, testInfo) => {
  const headers = await loginAdmin(page)
  const user = await createFan(page, headers)
  const id = managerId()
  const member = await browser.newContext()
  const memberPage = await member.newPage()
  let team
  try {
    let modal = await edit(page, user)
    await expect(modal.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('USER')
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('MANAGER')
    await modal.getByLabel('Legacy manager ID').fill(String(id))
    await modal.screenshot({ path: testInfo.outputPath('edit-role-manager.png') })
    page.once('dialog', dialog => dialog.dismiss())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toBeVisible()
    expect((await (await page.request.get(`/api/admin/users/${user.id}/`)).json()).role).toBe('USER')
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    await page.reload()
    expect((await (await page.request.get(`/api/admin/users/${user.id}/`)).json()).legacy_manager_id).toBe(id)

    const origin = new URL(page.url()).origin
    await memberPage.goto(origin + '/login')
    await memberPage.getByPlaceholder(/you@example.com/i).fill(String(id))
    await memberPage.getByPlaceholder('Enter your password').fill(password)
    await memberPage.getByRole('button', { name: /Sign in securely/i }).click()
    await expect(memberPage).toHaveURL(/\/manager\/?$/)
    const teamResponse = await page.request.post('/api/admin/teams/', { headers, data: { local_name: 'Role', team_name: String(id), status: 'ACTIVE', accent_color: '#2563eb' } })
    expect(teamResponse.status()).toBe(201)
    team = await teamResponse.json()
    const managers = await (await page.request.get('/api/admin/managers/')).json()
    const profile = managers.find(manager => manager.user.id === user.id)
    expect((await page.request.post(`/api/admin/managers/${profile.id}/assignment/`, { headers, data: { action: 'assign', team_id: team.id } })).ok()).toBeTruthy()
    const player = await page.request.post('/api/admin/players/', { headers, data: { first_name: 'Keep', last_name: 'Player', position: 'Forward', team: team.id } })
    expect(player.status()).toBe(201)
    const playerId = (await player.json()).id

    modal = await edit(page, user)
    await expect(modal.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('MANAGER')
    await expect(modal.getByLabel('Legacy manager ID')).toHaveValue(String(id))
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('USER')
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    const stored = await (await page.request.get(`/api/admin/users/${user.id}/`)).json()
    expect(stored.role).toBe('USER')
    expect(stored.legacy_manager_id).toBeNull()
    expect((await (await page.request.get(`/api/admin/teams/${team.id}/`)).json()).manager).toBeNull()
    const players = await (await page.request.get(`/api/admin/players/?team=${team.id}`)).json()
    expect(players.results.find(player => player.id === playerId).team).toBe(team.id)
    expect((await memberPage.request.get(origin + '/api/auth/me/')).status()).toBe(401)
    await memberPage.goto(origin + '/login')
    await memberPage.getByPlaceholder(/you@example.com/i).fill(user.email)
    await memberPage.getByPlaceholder('Enter your password').fill(password)
    await memberPage.getByRole('button', { name: /Sign in securely/i }).click()
    await expect(memberPage).toHaveURL(/\/dashboard\/?$/)
  } finally {
    await member.close()
    if (team) await page.request.delete(`/api/admin/teams/${team.id}/`, { headers })
    await page.request.patch(`/api/admin/users/${user.id}/`, { headers, data: { is_active: false } })
  }
})

test('duplicate manager IDs retain edits and allow correction', async ({ page }) => {
  const headers = await loginAdmin(page)
  const user = await createFan(page, headers)
  try {
    const managers = await (await page.request.get('/api/admin/managers/')).json()
    const modal = await edit(page, user)
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('MANAGER')
    await modal.getByLabel('Legacy manager ID').fill(String(managers[0].legacy_manager_id))
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal.getByRole('alert')).toContainText('A manager with this ID already exists.')
    await expect(modal.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('MANAGER')
    await modal.getByLabel('Legacy manager ID').fill(String(managerId()))
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    expect((await (await page.request.get(`/api/admin/users/${user.id}/`)).json()).role).toBe('MANAGER')
  } finally {
    await page.request.patch(`/api/admin/users/${user.id}/`, { headers, data: { is_active: false } })
  }
})

test('role change stays confirmed when list refresh fails and retry does not repeat PATCH', async ({ page }) => {
  const headers = await loginAdmin(page)
  const user = await createFan(page, headers)
  const modal = await edit(page, user)
  let unavailable = true
  let patches = 0
  await page.route('**/api/admin/users/?*', route => unavailable ? route.fulfill({ status: 503, json: { detail: 'Directory unavailable.' } }) : route.continue())
  page.on('request', request => { if (request.method() === 'PATCH' && request.url().endsWith(`/api/admin/users/${user.id}/`)) patches += 1 })
  try {
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('MANAGER')
    await modal.getByLabel('Legacy manager ID').fill(String(managerId()))
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    await expect(page.getByText('Account details saved.', { exact: true })).toBeVisible()
    await expect(page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })).toBeVisible()
    unavailable = false
    await page.getByRole('button', { name: 'Refresh data', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })).toHaveCount(0)
    expect(patches).toBe(1)
  } finally {
    await page.unroute('**/api/admin/users/?*')
    await page.request.patch(`/api/admin/users/${user.id}/`, { headers, data: { is_active: false } })
  }
})

test('Administrator is an editable role with control-centre access and can switch back to Manager', async ({ page, browser }, testInfo) => {
  const headers = await loginAdmin(page)
  const user = await createFan(page, headers)
  const promotedContext = await browser.newContext()
  const promoted = await promotedContext.newPage()
  try {
    let modal = await edit(page, user)
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('ADMIN')
    await expect(modal.getByLabel('Legacy manager ID')).toHaveCount(0)
    await modal.screenshot({ path: testInfo.outputPath('edit-role-admin.png') })
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    let stored = await (await page.request.get(`/api/admin/users/${user.id}/`)).json()
    expect(stored.role).toBe('ADMIN')
    expect(stored.is_staff).toBe(true)
    const origin = new URL(page.url()).origin
    await promoted.goto(origin + '/control/login')
    await promoted.getByLabel('Administrator email').fill(user.email)
    await promoted.getByLabel('Password', { exact: true }).fill(password)
    await promoted.getByRole('button', { name: /Enter control centre/i }).click()
    await expect(promoted.getByRole('heading', { name: 'Operations overview', exact: true })).toBeVisible()

    // The original administrator can still find and edit the promoted account.
    modal = await edit(page, user)
    await expect(modal.getByRole('combobox', { name: 'Role', exact: true })).toHaveValue('ADMIN')
    await modal.getByRole('combobox', { name: 'Role', exact: true }).selectOption('MANAGER')
    const id = managerId()
    await modal.getByLabel('Legacy manager ID').fill(String(id))
    page.once('dialog', dialog => dialog.accept())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    stored = await (await page.request.get(`/api/admin/users/${user.id}/`)).json()
    expect(stored.role).toBe('MANAGER')
    expect(stored.is_staff).toBe(false)
    expect(stored.legacy_manager_id).toBe(id)
    expect((await promoted.request.get(origin + '/api/auth/me/')).status()).toBe(401)
    await promoted.goto(origin + '/login')
    await promoted.getByPlaceholder(/you@example.com/i).fill(String(id))
    await promoted.getByPlaceholder('Enter your password').fill(password)
    await promoted.getByRole('button', { name: /Sign in securely/i }).click()
    await expect(promoted).toHaveURL(/\/manager\/?$/)
  } finally {
    await promotedContext.close()
    await page.request.patch(`/api/admin/users/${user.id}/`, { headers, data: { is_active: false } })
  }
})
