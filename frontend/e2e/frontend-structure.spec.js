import { expect, test } from '@playwright/test'

async function adminLogin(page) {
  await page.request.get('/api/csrf/')
  const response = await page.request.post('/api/admin/auth/login/', {
    data: { identifier: 'admin@teamflow.demo', password: 'Admin@12345' },
  })
  expect(response.ok()).toBeTruthy()
}

for (const [route, name, columns, filters] of [
  ['teams', 'Teams', 6, ['Search teams', 'Filter team status']],
  ['players', 'Players', 6, ['Search players', 'Filter players by team', 'Filter player status']],
  ['users', 'Accounts', 7, ['Search accounts', 'Filter account role', 'Filter account status']],
  ['audit', 'Audit log', 6, ['Search audit log', 'Filter audit action']],
]) {
  test(`${name} exposes named filters and table relationships at desktop widths`, async ({ page }, testInfo) => {
    await adminLogin(page)
    await page.goto(`/control/${route}`)
    const table = page.getByRole('table', { name, exact: true })
    await expect(table).toBeVisible()
    await expect(table.getByRole('columnheader')).toHaveCount(columns)
    await expect(table.getByRole('cell').first()).toBeVisible()
    const rows = table.getByRole('row')
    for (let index = 1; index < await rows.count(); index += 1) {
      await expect(rows.nth(index).getByRole('cell')).toHaveCount(columns)
    }
    for (const label of filters) await expect(page.getByLabel(label, { exact: true })).toBeVisible()
    for (const width of [1280, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      // Each data cell stays aligned with its corresponding header after reformatting.
      const headers = await table.getByRole('columnheader').all()
      const cells = await rows.nth(1).getByRole('cell').all()
      for (let index = 0; index < columns; index += 1) {
        const header = await headers[index].boundingBox()
        const cell = await cells[index].boundingBox()
        expect(Math.abs(header.x - cell.x)).toBeLessThanOrEqual(1)
        expect(Math.abs(header.width - cell.width)).toBeLessThanOrEqual(1)
      }
      await page.screenshot({ path: testInfo.outputPath(`${route}-${width}.png`), fullPage: true })
    }
  })
}

for (const [route, buttonName, dialogName] of [
  ['teams', 'Create team', 'Create team'],
  ['players', 'Register player', 'Register player'],
  ['users', 'Create account', 'Create account'],
  ['teams', /^(Assign manager to|Replace manager of) /, /^(Assign manager|Replace manager)$/],
]) {
  test(`${String(dialogName)} retains keyboard focus and restores its trigger`, async ({ page }) => {
    await adminLogin(page)
    await page.goto(`/control/${route}`)
    const trigger = page.getByRole('button', { name: buttonName, exact: typeof buttonName === 'string' }).first()
    await trigger.click()
    const dialog = page.getByRole('dialog', { name: dialogName, exact: typeof dialogName === 'string' })
    await expect(dialog).toBeFocused()
    const close = dialog.getByRole('button', { name: 'Close dialog', exact: true })
    await page.keyboard.press('Tab')
    await expect(close).toBeFocused()
    // Shift+Tab from the first control wraps to the final enabled control.
    await page.keyboard.press('Shift+Tab')
    const lastEnabled = dialog.locator('button:enabled').last()
    await expect(lastEnabled).toBeFocused()
    await page.keyboard.press('Tab')
    await expect(close).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await expect(trigger).toBeFocused()
  })
}
