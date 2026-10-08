import { expect, test } from '@playwright/test'

async function adminLogin(page) {
  await page.goto('/control/login')
  await page.getByLabel('Administrator email').fill('admin@teamflow.demo')
  await page.getByLabel('Password', { exact: true }).fill('Admin@12345')
  await page.getByRole('button', { name: /Enter control centre/i }).click()
  await expect(page.getByRole('heading', { name: 'Operations overview' })).toBeVisible()
}

async function memberLogin(page, identifier, password) {
  await page.goto('/login')
  await page.getByPlaceholder(/you@example.com/i).fill(identifier)
  await page.getByPlaceholder('Enter your password').fill(password)
  await page.getByRole('button', { name: /Sign in securely/i }).click()
  await expect(page).toHaveURL(/\/(manager|dashboard)\/?$/)
}

// These tests create isolated, uniquely named fixtures. Run against the disposable
// E2E database described in docs/TESTING.md, never a submitted demonstration DB.
async function write(page, method, path, data) {
  await page.request.get('/api/csrf/')
  const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'csrftoken')?.value
  const response = await page.request[method](`/api${path}`, { data, headers: { 'X-CSRFToken': csrf || '' } })
  expect(response.ok(), await response.text()).toBeTruthy()
  return response.status() === 204 ? null : response.json()
}

function fixtureId(browserName) { return `${browserName}-${Date.now()}-${Math.floor(Math.random() * 10000)}` }

test('supporter registration, profile and archived favourites match the SRS', async ({ page, browser, browserName, baseURL }, testInfo) => {
  test.setTimeout(90_000)
  const suffix = fixtureId(browserName)
  const adminContext = await browser.newContext({ baseURL })
  const admin = await adminContext.newPage()
  await adminLogin(admin)
  const team = await write(admin, 'post', '/admin/teams/', { local_name: `SRS ${suffix}`, team_name: 'Comets', accent_color: '#123abc', status: 'ACTIVE', founded_year: 2001 })
  try {
    await page.goto('/register')
    await page.getByLabel('First name').fill('Browser')
    await page.getByLabel('Last name').fill('Supporter')
    await page.getByLabel('Username').fill(`fan-${suffix}`)
    await page.getByLabel('Email address').fill(`fan-${suffix}@example.com`)
    await page.getByLabel('Password', { exact: true }).fill('V7!q2Yb9')
    await page.getByLabel('Confirm password').fill('V7!q2Yb9')
    await page.getByRole('button', { name: 'Create supporter account' }).click()
    await expect(page.getByRole('heading', { name: /Good to see you, Browser/i })).toBeVisible()
    await page.getByRole('link', { name: 'Profile settings' }).click()
    await page.getByLabel('Phone', { exact: true }).fill('0412345678')
    await page.getByRole('button', { name: 'Save changes' }).click()
    await expect(page.getByText('Profile changes saved.')).toBeVisible()
    await page.goto(`/teams/${team.slug}`)
    await page.getByRole('button', { name: 'Follow club' }).click()
    await expect(page.getByRole('button', { name: 'Remove favourite' })).toBeVisible()
    // A repeated add must keep the existing relationship.
    const repeated = await write(page, 'post', `/favourites/${team.id}/`, {})
    expect(repeated.is_favourite).toBe(true)
    await write(admin, 'patch', `/admin/teams/${team.id}/`, { status: 'ARCHIVED' })
    await page.goto('/dashboard')
    const card = page.locator('.team-card').filter({ hasText: 'Comets' })
    await expect(card.getByText('archived club')).toBeVisible()
    await expect(card.getByRole('link')).toHaveCount(0)
    await page.screenshot({ path: testInfo.outputPath('archived-favourite.png'), fullPage: true })
    await card.getByRole('button', { name: 'Stop following Comets' }).click()
    await expect(card).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Your club list is waiting' })).toBeVisible()
    const loggedOut = page.waitForResponse((response) => response.url().endsWith('/api/auth/logout/') && response.request().method() === 'POST')
    await page.getByRole('button', { name: 'Sign out' }).click()
    expect((await loggedOut).status()).toBe(205)
    // Clearing auth can let the protected-route guard reach /login before
    // the layout's home navigation. Both are completed, signed-out states.
    await expect(page).toHaveURL(/\/(?:login)?$/)
    await expect(page.getByRole('link', { name: 'Sign in', exact: true })).toBeVisible()
    await page.goto('/dashboard')
    await expect(page.getByRole('heading', { name: 'Sign in to TeamFlow' })).toBeVisible()
  } finally {
    await write(admin, 'delete', `/admin/teams/${team.id}/`)
    await adminContext.close()
  }
})

test('manager self-assignment, complete roster and empty-slot selection match the SRS', async ({ page, browser, browserName, baseURL }, testInfo) => {
  test.setTimeout(90_000)
  const suffix = fixtureId(browserName)
  const adminContext = await browser.newContext({ baseURL })
  const admin = await adminContext.newPage()
  await adminLogin(admin)
  const account = await write(admin, 'post', '/admin/users/', { username: `mgr-${suffix}`, email: `mgr-${suffix}@example.com`, first_name: 'Roster', last_name: 'Manager', role: 'MANAGER', is_active: true, avatar_color: '#123abc', password: 'Q8!z7Xb2', password_confirm: 'Q8!z7Xb2', legacy_manager_id: Math.floor(Date.now() % 1000000000) })
  const team = await write(admin, 'post', '/admin/teams/', { local_name: `SRS ${suffix}`, team_name: 'Meteors', accent_color: '#123abc', status: 'ACTIVE' })
  try {
    await write(admin, 'post', '/admin/players/', { first_name: 'Retained', last_name: 'Released', position: 'Forward', jersey_number: 99, team: team.id, status: 'RELEASED' })
    await memberLogin(page, account.username, 'Q8!z7Xb2')
    await page.goto('/manager/assignment')
    const club = page.locator('.assignment-grid article').filter({ hasText: team.local_name })
    await club.getByRole('button', { name: 'Accept appointment' }).click()
    await expect(page.getByRole('heading', { name: team.display_name })).toBeVisible()
    await expect(page.getByRole('button', { name: /Accept appointment|Switch/i })).toHaveCount(0)
    await page.goto('/manager/roster')
    await expect(page.locator('.complete-roster').getByText('Retained Released')).toBeVisible()
    await expect(page.locator('.roster-table-panel').first().getByText('Retained Released')).toBeVisible()
    await expect(page.getByText('Only active players can be selected')).toBeVisible()
    for (const firstName of ['Selected', 'Waiting']) {
      await page.getByRole('button', { name: 'Sign player', exact: true }).click()
      const modal = page.getByRole('dialog', { name: 'Add player to waitlist' })
      await modal.getByLabel('First name').fill(firstName)
      await modal.getByLabel('Last name').fill('Browser')
      await modal.getByRole('button', { name: 'Sign player', exact: true }).click()
      await expect(modal).toHaveCount(0)
    }
    const selected = page.locator('.roster-table-panel').first().locator('.table-row').filter({ hasText: 'Selected Browser' })
    await selected.getByRole('combobox').selectOption('1')
    await selected.getByRole('button', { name: 'Assign', exact: true }).click()
    await expect(page.locator('.slot-card.filled').getByText('Selected Browser')).toBeVisible()
    const waiting = page.locator('.roster-table-panel').first().locator('.table-row').filter({ hasText: 'Waiting Browser' })
    await expect(waiting.getByRole('combobox').locator('option')).toHaveText(['Choose empty slot', 'Slot 2', 'Slot 3', 'Slot 4', 'Slot 5'])
    await page.screenshot({ path: testInfo.outputPath('complete-manager-roster.png'), fullPage: true })
    await page.getByRole('button', { name: 'Return to waitlist' }).click()
    await expect(page.locator('.slot-card.filled')).toHaveCount(0)
    await expect(page.locator('.complete-roster').getByText('Selected Browser')).toBeVisible()
    // Status changes end the appointment and revoke roster tools.
    await write(admin, 'patch', `/admin/teams/${team.id}/`, { status: 'INACTIVE' })
    await page.goto('/manager/roster')
    await expect(page.getByRole('heading', { name: 'Choose a club first' })).toBeVisible()
  } finally {
    await write(admin, 'delete', `/admin/teams/${team.id}/`)
    await adminContext.close()
  }
})

test('administrator can view/edit accounts and create/edit/assign/replace/remove teams', async ({ page, browserName }, testInfo) => {
  test.setTimeout(90_000)
  const suffix = fixtureId(browserName)
  await adminLogin(page)
  const managers = []
  for (const [index, name] of ['Incoming', 'Replacement'].entries()) {
    managers.push(await write(page, 'post', '/admin/users/', { username: `admin-mgr-${index}-${suffix}`, email: `admin-mgr-${index}-${suffix}@example.com`, first_name: name, last_name: suffix, role: 'MANAGER', is_active: true, avatar_color: '#123abc', password: 'Q8!z7Xb2', password_confirm: 'Q8!z7Xb2', legacy_manager_id: Math.floor(Date.now() % 1000000000) + index + 10000 }))
  }
  await page.goto('/control/users')
  await page.getByRole('textbox', { name: 'Search accounts' }).fill(managers[0].username)
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
  await page.getByRole('button', { name: `View ${managers[0].display_name}` }).click()
  let modal = page.getByRole('dialog', { name: 'Account details' })
  await expect(modal.getByText(managers[0].email, { exact: true })).toBeVisible()
  await expect(modal.getByText('Avatar colour', { exact: true })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('account-details.png'), fullPage: true })
  await modal.getByRole('button', { name: 'Edit account' }).click()
  modal = page.getByRole('dialog', { name: 'Edit account' })
  await modal.getByLabel('Phone', { exact: true }).fill('0498765432')
  await page.screenshot({ path: testInfo.outputPath('account-editor.png'), fullPage: true })
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Account details saved.')).toBeVisible()
  page.once('dialog', (confirmation) => confirmation.accept())
  await page.getByRole('button', { name: 'Disable', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Enable', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Enable', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Disable', exact: true })).toBeVisible()
  await page.goto('/control/teams')
  await page.getByRole('button', { name: 'Create team', exact: true }).click()
  modal = page.getByRole('dialog', { name: 'Create team' })
  await modal.getByLabel('Local name').fill(`SRS ${suffix}`)
  await modal.getByLabel('Team name').fill('Orbiters')
  await modal.getByLabel('Founded year').fill('1800')
  await modal.getByRole('combobox', { name: 'Status', exact: true }).selectOption('ACTIVE')
  await modal.getByLabel('URL slug (optional)').fill(`srs-${suffix}`)
  const created = page.waitForResponse((response) => response.url().endsWith('/api/admin/teams/') && response.request().method() === 'POST')
  await modal.getByRole('button', { name: 'Create team', exact: true }).click()
  const team = await (await created).json()
  try {
    await expect(modal).toHaveCount(0)
    await page.getByRole('textbox', { name: 'Search teams' }).fill(`SRS ${suffix}`)
    await page.getByRole('button', { name: 'Apply', exact: true }).click()
    const row = page.locator('.teams-table .admin-tr').filter({ hasText: `SRS ${suffix}` })
    await row.getByRole('button', { name: /Assign manager to/i }).click()
    modal = page.getByRole('dialog', { name: 'Assign manager' })
    await modal.getByLabel('Eligible manager').selectOption({ label: `${managers[0].display_name} · #${managers[0].legacy_manager_id}` })
    await modal.getByRole('button', { name: 'Assign manager', exact: true }).click()
    await expect(row.getByText(managers[0].display_name)).toBeVisible()
    await row.getByRole('button', { name: /Replace manager of/i }).click()
    modal = page.getByRole('dialog', { name: 'Replace manager' })
    await modal.getByLabel('Eligible manager').selectOption({ label: `${managers[1].display_name} · #${managers[1].legacy_manager_id}` })
    await page.screenshot({ path: testInfo.outputPath('replace-manager.png'), fullPage: true })
    const replacementRequests = []
    const recordReplacement = (request) => {
      if (request.method() === 'POST' && request.url().includes('/assignment/')) replacementRequests.push(request.postDataJSON())
    }
    page.on('request', recordReplacement)
    await modal.getByRole('button', { name: 'Confirm replacement' }).click()
    await expect(row.getByText(managers[1].display_name)).toBeVisible()
    page.off('request', recordReplacement)
    expect(replacementRequests).toEqual([{ action: 'replace', team_id: team.id }])
    page.once('dialog', (confirmation) => confirmation.accept())
    await row.getByRole('button', { name: /Remove manager of/i }).click()
    await expect(row.getByRole('button', { name: /Assign manager to/i })).toBeVisible()
    await row.getByRole('button', { name: /Edit SRS/i }).click()
    modal = page.getByRole('dialog', { name: 'Edit team' })
    await modal.getByLabel('Description').fill('Updated through the complete team editor.')
    await modal.getByRole('combobox', { name: 'Status', exact: true }).selectOption('ARCHIVED')
    await page.screenshot({ path: testInfo.outputPath('team-editor.png'), fullPage: true })
    await modal.getByRole('button', { name: 'Save changes' }).click()
    await expect(row.getByText('archived', { exact: true })).toBeVisible()
    await expect(row.getByRole('link')).toHaveCount(0)
    await expect(row.getByRole('button', { name: /Assign manager to/i })).toHaveCount(0)
  } finally { await write(page, 'delete', `/admin/teams/${team.id}/`) }
})
