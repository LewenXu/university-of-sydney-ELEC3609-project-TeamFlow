import { expect, test } from '@playwright/test'

async function login(page) {
  await page.request.get('/api/csrf/')
  const response = await page.request.post('/api/auth/login/', { data: { identifier: '12345', password: 'Manager@123' } })
  expect(response.ok()).toBeTruthy()
  const csrf = (await page.context().cookies()).find(cookie => cookie.name === 'csrftoken')?.value
  return { 'X-CSRFToken': csrf || '' }
}
async function sign(page, suffix) {
  await page.goto('/manager/roster')
  await page.getByRole('button', { name: 'Sign player', exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'Add player to waitlist', exact: true })
  await modal.getByLabel('First name').fill('Crud')
  await modal.getByLabel('Last name').fill(suffix)
  await modal.getByLabel('Jersey number').fill('18')
  await modal.getByRole('button', { name: 'Sign player', exact: true }).click()
  await expect(modal).toHaveCount(0)
  const roster = await (await page.request.get('/api/manager/roster/')).json()
  return roster.all_players.find(player => player.last_name === suffix)
}

test('manager can sign, view, edit and permanently delete an own-team active player', async ({ page }, testInfo) => {
  const headers = await login(page)
  const before = await (await page.request.get('/api/manager/roster/')).json()
  const slot = before.active_slots.find(slot => !slot.player) || before.active_slots[0]
  let player
  try {
    if (slot.player) expect((await page.request.post(`/api/manager/players/${slot.player.id}/waitlist/`, { headers })).ok()).toBeTruthy()
    player = await sign(page, `Crud${Date.now()}`)
    expect((await page.request.post('/api/manager/lineup/', { headers, data: { player_id: player.id, slot_number: slot.slot_number } })).ok()).toBeTruthy()
    await page.reload()
    const edit = page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true })
    await edit.click()
    const modal = page.getByRole('dialog', { name: 'Edit player', exact: true })
    await modal.getByLabel('First name').fill('Updated')
    await modal.getByLabel('Position').selectOption('Centre')
    await modal.getByLabel('Jersey number').fill('99')
    await modal.getByRole('combobox', { name: 'Status', exact: true }).selectOption('INJURED')
    await modal.screenshot({ path: testInfo.outputPath('manager-player-edit.png') })
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    await page.reload()
    const updatedName = `Updated ${player.last_name}`
    const row = page.locator('.complete-roster .table-row').filter({ hasText: updatedName })
    await expect(row).toContainText('Centre')
    await expect(row).toContainText('#99')
    await expect(row).toContainText('Waitlist')
    await expect(row).toContainText('injured')
    const stored = await (await page.request.get(`/api/manager/players/${player.id}/`)).json()
    expect(stored.active_slot).toBeNull()
    expect(stored.first_name).toBe('Updated')
    await page.screenshot({ path: testInfo.outputPath('manager-roster-actions.png'), fullPage: true })
    page.once('dialog', dialog => dialog.dismiss())
    await row.getByRole('button', { name: `Delete ${updatedName}`, exact: true }).click()
    await expect(row).toBeVisible()
    page.once('dialog', dialog => dialog.accept())
    await row.getByRole('button', { name: `Delete ${updatedName}`, exact: true }).click()
    await expect(row).toHaveCount(0)
    expect((await page.request.get(`/api/manager/players/${player.id}/`)).status()).toBe(404)
  } finally {
    if (player) await page.request.delete(`/api/manager/players/${player.id}/`, { headers })
    if (slot.player) expect((await page.request.post('/api/manager/lineup/', { headers, data: { player_id: slot.player.id, slot_number: slot.slot_number } })).ok()).toBeTruthy()
  }
})

test('failed edit preserves input, and Escape discards it without changing the player', async ({ page }) => {
  const headers = await login(page)
  const player = await sign(page, `Retry${Date.now()}`)
  try {
    await page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true }).click()
    const modal = page.getByRole('dialog', { name: 'Edit player', exact: true })
    await modal.getByLabel('First name').fill('RetryName')
    await page.route(`**/api/manager/players/${player.id}/`, route => route.request().method() === 'PATCH'
      ? route.fulfill({ status: 400, json: { first_name: ['Please try a different name.'] } }) : route.continue())
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal.getByRole('alert')).toContainText('Please try a different name.')
    await expect(modal.getByLabel('First name')).toHaveValue('RetryName')
    await page.keyboard.press('Escape')
    await expect(modal).toHaveCount(0)
    await expect(page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true })).toBeFocused()
    await page.unroute(`**/api/manager/players/${player.id}/`)
    await page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true }).click()
    await expect(modal.getByLabel('First name')).toHaveValue('Crud')
    await modal.getByLabel('First name').fill('Saved')
    await modal.getByLabel('Jersey number').fill('')
    await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
    await expect(modal).toHaveCount(0)
    const stored = await (await page.request.get(`/api/manager/players/${player.id}/`)).json()
    expect(stored.first_name).toBe('Saved')
    expect(stored.jersey_number).toBeNull()
  } finally {
    await page.request.delete(`/api/manager/players/${player.id}/`, { headers })
  }
})

for (const operation of ['edit', 'delete']) {
  test(`successful ${operation} is not repeated when roster refresh fails`, async ({ page }) => {
    const headers = await login(page)
    const player = await sign(page, `Refresh${operation}${Date.now()}`)
    let unavailable = true
    let writes = 0
    page.on('request', request => { if (request.url().endsWith(`/api/manager/players/${player.id}/`) && request.method() === (operation === 'edit' ? 'PATCH' : 'DELETE')) writes += 1 })
    await page.route('**/api/manager/roster/', route => unavailable ? route.fulfill({ status: 503, json: { detail: 'Roster unavailable.' } }) : route.continue())
    try {
      if (operation === 'edit') {
        await page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true }).click()
        const modal = page.getByRole('dialog', { name: 'Edit player', exact: true })
        await modal.getByLabel('First name').fill('Confirmed')
        await modal.getByRole('button', { name: 'Save changes', exact: true }).click()
        await expect(modal).toHaveCount(0)
        await expect(page.getByText('Player details saved.', { exact: true })).toBeVisible()
      } else {
        page.once('dialog', dialog => dialog.accept())
        await page.getByRole('button', { name: `Delete ${player.full_name}`, exact: true }).click()
        await expect(page.getByText(`${player.full_name} deleted.`, { exact: true })).toBeVisible()
      }
      await expect(page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })).toBeVisible()
      await expect(page.getByRole('button', { name: `Edit ${player.full_name}`, exact: true })).toBeDisabled()
      unavailable = false
      await page.getByRole('button', { name: 'Refresh data', exact: true }).click()
      await expect(page.getByRole('alert').filter({ hasText: 'Displayed data may be out of date.' })).toHaveCount(0)
      expect(writes).toBe(1)
    } finally {
      await page.unroute('**/api/manager/roster/')
      await page.request.delete(`/api/manager/players/${player.id}/`, { headers })
    }
  })
}
