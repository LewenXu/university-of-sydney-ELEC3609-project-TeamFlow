import { expect, test } from '@playwright/test'

async function openRegistry(page) {
  await page.goto('/control/login')
  await page.getByLabel('Administrator email').fill('admin@teamflow.demo')
  await page.getByLabel('Password', { exact: true }).fill('Admin@12345')
  await page.getByRole('button', { name: /Enter control centre/i }).click()
  await expect(page.getByRole('heading', { name: 'Operations overview' })).toBeVisible()
  await page.goto('/control/players')
  await expect(page.getByRole('button', { name: 'Register player', exact: true })).toBeVisible()
}

async function search(page, query) {
  await page.getByPlaceholder('Search name or position').fill(query)
  await page.getByRole('button', { name: 'Apply', exact: true }).click()
}

async function createPlayer(page) {
  const lastName = `EditTest${Date.now()}`
  await page.getByRole('button', { name: 'Register player', exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'Register player' })
  await modal.getByLabel('First name').fill('Original')
  await modal.getByLabel('Last name').fill(lastName)
  await modal.getByLabel('Jersey number').fill('21')
  await modal.getByRole('button', { name: 'Register player', exact: true }).click()
  await expect(modal).toHaveCount(0)
  await search(page, lastName)
  return lastName
}

test('administrator can register, edit every field and persist player changes', async ({ page }, testInfo) => {
  await openRegistry(page)
  const lastName = await createPlayer(page)
  await page.getByRole('button', { name: `Edit Original ${lastName}`, exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'Edit player' })
  await expect(modal.getByLabel('First name')).toHaveValue('Original')
  await expect(modal.getByLabel('Last name')).toHaveValue(lastName)
  await expect(modal.getByLabel('Position')).toHaveValue('Fullback')
  await expect(modal.getByLabel('Jersey number')).toHaveValue('21')
  await expect(modal.getByRole('combobox', { name: 'Team', exact: true })).toHaveValue('')
  await expect(modal.getByLabel('Status')).toHaveValue('ACTIVE')
  const team = modal.getByRole('combobox', { name: 'Team', exact: true })
  const teamId = await team.locator('option').nth(1).getAttribute('value')
  await modal.getByLabel('First name').fill('Updated')
  await modal.getByLabel('Last name').fill(`${lastName}Saved`)
  await team.selectOption(teamId)
  await modal.getByLabel('Position').selectOption('Wing')
  await modal.getByLabel('Jersey number').fill('99')
  await modal.getByLabel('Status').selectOption('INJURED')
  await page.screenshot({ path: testInfo.outputPath('player-editor.png'), fullPage: true })
  const saved = page.waitForResponse((response) => response.url().includes('/api/admin/players/') && response.request().method() === 'PATCH')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  expect((await saved).status()).toBe(200)
  await expect(modal).toHaveCount(0)
  await expect(page.getByText('Player details saved.', { exact: true })).toBeVisible()
  await page.reload()
  await search(page, `${lastName}Saved`)
  await page.getByRole('button', { name: `Edit Updated ${lastName}Saved`, exact: true }).click()
  await expect(modal.getByLabel('First name')).toHaveValue('Updated')
  await expect(modal.getByLabel('Last name')).toHaveValue(`${lastName}Saved`)
  await expect(team).toHaveValue(teamId)
  await expect(modal.getByLabel('Position')).toHaveValue('Wing')
  await expect(modal.getByLabel('Jersey number')).toHaveValue('99')
  await expect(modal.getByLabel('Status')).toHaveValue('INJURED')
  // Optional fields must be clearable rather than retaining their old values.
  await team.selectOption('')
  await modal.getByLabel('Jersey number').fill('')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(modal).toHaveCount(0)
  await page.getByRole('button', { name: `Edit Updated ${lastName}Saved`, exact: true }).click()
  await expect(team).toHaveValue('')
  await expect(modal.getByLabel('Jersey number')).toHaveValue('')
})

test('cancel and Escape discard edits, and registration starts with an empty form', async ({ page }) => {
  await openRegistry(page)
  const lastName = await createPlayer(page)
  const edit = page.getByRole('button', { name: `Edit Original ${lastName}`, exact: true })
  let patches = 0
  page.on('request', (request) => {
    if (request.method() === 'PATCH' && request.url().includes('/api/admin/players/')) patches += 1
  })
  for (const close of ['Cancel', 'Escape', 'Close dialog']) {
    await edit.click()
    const modal = page.getByRole('dialog', { name: 'Edit player' })
    await expect(modal.getByLabel('First name')).toHaveValue('Original')
    await modal.getByLabel('First name').fill('Discarded')
    if (close === 'Escape') await page.keyboard.press('Escape')
    else await modal.getByRole('button', { name: close, exact: true }).click()
    await expect(modal).toHaveCount(0)
    await expect(edit).toBeFocused()
  }
  expect(patches).toBe(0)
  await page.getByRole('button', { name: 'Register player', exact: true }).click()
  const registration = page.getByRole('dialog', { name: 'Register player' })
  await expect(registration.getByLabel('First name')).toHaveValue('')
  await expect(registration.getByLabel('Last name')).toHaveValue('')
  await expect(registration.getByLabel('Jersey number')).toHaveValue('')
})

test('invalid input is blocked and a failed save retains edits for retry', async ({ page }) => {
  await openRegistry(page)
  const lastName = await createPlayer(page)
  await page.getByRole('button', { name: `Edit Original ${lastName}`, exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'Edit player' })
  let patches = 0
  let fail = true
  await page.route('**/api/admin/players/*/', async (route) => {
    if (route.request().method() !== 'PATCH') return route.continue()
    patches += 1
    if (fail) return route.fulfill({ status: 400, json: { first_name: ['Please choose a valid name.'] } })
    return route.continue()
  })
  await modal.getByLabel('First name').fill('')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  expect(await modal.getByLabel('First name').evaluate((input) => input.validity.valueMissing)).toBe(true)
  await modal.getByLabel('First name').fill('Recovered')
  for (const invalid of ['0', '100', '1.5']) {
    await modal.getByLabel('Jersey number').fill(invalid)
    await modal.getByRole('button', { name: 'Save changes' }).click()
    expect(await modal.getByLabel('Jersey number').evaluate((input) => input.validity.valid)).toBe(false)
  }
  expect(patches).toBe(0)
  await modal.getByLabel('Jersey number').fill('42')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(modal.getByRole('alert')).toHaveText('Please choose a valid name.')
  await expect(modal.getByLabel('First name')).toHaveValue('Recovered')
  await expect(modal.getByLabel('Jersey number')).toHaveValue('42')
  await expect(modal.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  fail = false
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(modal).toHaveCount(0)
  await expect(page.getByRole('button', { name: `Edit Recovered ${lastName}`, exact: true })).toBeVisible()
  expect(patches).toBe(2)
})
