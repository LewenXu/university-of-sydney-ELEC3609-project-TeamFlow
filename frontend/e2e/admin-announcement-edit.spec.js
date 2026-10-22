import { expect, test } from '@playwright/test'

async function openAnnouncements(page) {
  await page.goto('/control/login')
  await page.getByLabel('Administrator email').fill('admin@teamflow.demo')
  await page.getByLabel('Password', { exact: true }).fill('Admin@12345')
  await page.getByRole('button', { name: /Enter control centre/i }).click()
  await expect(page.getByRole('heading', { name: 'Operations overview' })).toBeVisible()
  await page.goto('/control/announcements')
  await expect(page.getByRole('button', { name: 'New announcement', exact: true })).toBeVisible()
}

async function createAnnouncement(page, status = 'DRAFT') {
  const title = `Announcement edit ${Date.now()}`
  await page.getByRole('button', { name: 'New announcement', exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'New announcement' })
  await modal.getByLabel('Headline').fill(title)
  await modal.getByLabel('Message').fill('Original complete message.\nSecond line of the announcement.')
  await modal.getByRole('combobox').selectOption(status)
  const created = page.waitForResponse((response) => response.url().endsWith('/api/admin/announcements/') && response.request().method() === 'POST')
  await modal.getByRole('button', { name: status === 'PUBLISHED' ? 'Publish now' : 'Save draft' }).click()
  const item = await (await created).json()
  await expect(modal).toHaveCount(0)
  return item
}

for (const initialStatus of ['DRAFT', 'PUBLISHED', 'ARCHIVED']) {
  test(`administrator can edit a ${initialStatus.toLowerCase()} announcement and persist changes`, async ({ page }, testInfo) => {
    await openAnnouncements(page)
    const item = await createAnnouncement(page, initialStatus === 'PUBLISHED' ? 'PUBLISHED' : 'DRAFT')
    const card = page.locator('.announcement-admin-card').filter({ has: page.getByRole('heading', { name: item.title, exact: true }) })
    if (initialStatus === 'ARCHIVED') {
      await card.getByRole('button', { name: 'Archive', exact: true }).click()
      await expect(card.locator('.status-pill')).toHaveText('archived')
    }
    await card.getByRole('button', { name: `Edit ${item.title}`, exact: true }).click()
    const modal = page.getByRole('dialog', { name: 'Edit announcement' })
    await expect(modal.getByLabel('Headline')).toHaveValue(item.title)
    await expect(modal.getByLabel('Message')).toHaveValue(item.body)
    await expect(modal.getByRole('combobox', { name: 'Status' })).toHaveValue(initialStatus)
    const title = `${item.title} updated`
    const message = 'Updated full announcement.\nNew second line.'
    const nextStatus = initialStatus === 'PUBLISHED' ? 'DRAFT' : 'PUBLISHED'
    await modal.getByLabel('Headline').fill(title)
    await modal.getByLabel('Message').fill(message)
    await modal.getByRole('combobox', { name: 'Status' }).selectOption(nextStatus)
    if (initialStatus === 'DRAFT') await page.screenshot({ path: testInfo.outputPath('announcement-editor.png'), fullPage: true })
    const saved = page.waitForResponse((response) => response.url().endsWith(`/api/admin/announcements/${item.id}/`) && response.request().method() === 'PATCH')
    await modal.getByRole('button', { name: 'Save changes' }).click()
    expect((await saved).status()).toBe(200)
    await expect(modal).toHaveCount(0)
    await expect(page.getByText('Announcement changes saved.', { exact: true })).toBeVisible()
    await page.reload()
    await page.getByRole('button', { name: `Edit ${title}`, exact: true }).click()
    await expect(modal.getByLabel('Headline')).toHaveValue(title)
    await expect(modal.getByLabel('Message')).toHaveValue(message)
    await expect(modal.getByRole('combobox', { name: 'Status' })).toHaveValue(nextStatus)
    // The public feed must reflect publication and content changes.
    const home = await page.request.get('/api/home/')
    expect(home.ok()).toBeTruthy()
    const publicContent = await home.text()
    if (nextStatus === 'PUBLISHED') expect(publicContent).toContain(title)
    else expect(publicContent).not.toContain(title)
    // Editing supports moving any announcement into the archived state.
    await modal.getByRole('combobox', { name: 'Status' }).selectOption('ARCHIVED')
    await modal.getByRole('button', { name: 'Save changes' }).click()
    await expect(modal).toHaveCount(0)
    await page.getByRole('button', { name: 'Archived', exact: true }).click()
    const archived = page.locator('.announcement-admin-card').filter({ hasText: title })
    await expect(archived.locator('.status-pill')).toHaveText('archived')
    await expect(archived.getByRole('button', { name: `Edit ${title}`, exact: true })).toBeVisible()
  })
}

test('cancel and Escape discard announcement edits and new forms start empty', async ({ page }) => {
  await openAnnouncements(page)
  const item = await createAnnouncement(page)
  const edit = page.getByRole('button', { name: `Edit ${item.title}`, exact: true })
  let patches = 0
  page.on('request', (request) => {
    if (request.method() === 'PATCH' && request.url().includes('/api/admin/announcements/')) patches += 1
  })
  for (const close of ['Cancel', 'Escape', 'Close dialog']) {
    await edit.click()
    const modal = page.getByRole('dialog', { name: 'Edit announcement' })
    await expect(modal.getByLabel('Headline')).toHaveValue(item.title)
    await expect(modal.getByLabel('Message')).toHaveValue(item.body)
    await modal.getByLabel('Headline').fill('Discarded title')
    await modal.getByLabel('Message').fill('Discarded message')
    if (close === 'Escape') await page.keyboard.press('Escape')
    else await modal.getByRole('button', { name: close, exact: true }).click()
    await expect(modal).toHaveCount(0)
    await expect(edit).toBeFocused()
  }
  expect(patches).toBe(0)
  await page.getByRole('button', { name: 'New announcement', exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'New announcement' })
  await expect(modal.getByLabel('Headline')).toHaveValue('')
  await expect(modal.getByLabel('Message')).toHaveValue('')
  await expect(modal.getByRole('combobox')).toHaveValue('DRAFT')
})

test('announcement validation and failed saves preserve edits for retry', async ({ page }) => {
  await openAnnouncements(page)
  const item = await createAnnouncement(page)
  await page.getByRole('button', { name: `Edit ${item.title}`, exact: true }).click()
  const modal = page.getByRole('dialog', { name: 'Edit announcement' })
  let patches = 0
  let fail = true
  await page.route(`**/api/admin/announcements/${item.id}/`, async (route) => {
    if (route.request().method() !== 'PATCH') return route.continue()
    patches += 1
    if (fail) return route.fulfill({ status: 503, json: { detail: 'Temporary save failure.' } })
    return route.continue()
  })
  await modal.getByLabel('Headline').fill('')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  expect(await modal.getByLabel('Headline').evaluate((input) => input.validity.valueMissing)).toBe(true)
  await modal.getByLabel('Headline').fill(`${item.title} retry`)
  await modal.getByLabel('Message').fill('')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  expect(await modal.getByLabel('Message').evaluate((input) => input.validity.valueMissing)).toBe(true)
  expect(patches).toBe(0)
  await modal.getByLabel('Message').fill('Preserved message')
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(modal.getByRole('alert')).toHaveText('Temporary save failure.')
  await expect(modal.getByLabel('Headline')).toHaveValue(`${item.title} retry`)
  await expect(modal.getByLabel('Message')).toHaveValue('Preserved message')
  await expect(modal.getByRole('button', { name: 'Save changes' })).toBeEnabled()
  fail = false
  await modal.getByRole('button', { name: 'Save changes' }).click()
  await expect(modal).toHaveCount(0)
  await expect(page.getByRole('heading', { name: `${item.title} retry`, exact: true })).toBeVisible()
  expect(patches).toBe(2)
})
