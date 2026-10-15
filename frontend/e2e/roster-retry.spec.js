import { expect, test } from '@playwright/test'


for (const failure of ['server', 'network']) {
  test(`manager roster can retry after ${failure} failure`, async ({ page }) => {
    const pageErrors = []
    let outage = true
    let rosterRequests = 0

    page.on('pageerror', (error) => {
      pageErrors.push(error.message)
    })

    await page.goto('/login')
    await page.getByPlaceholder(/you@example.com/i).fill('12345')
    await page.getByPlaceholder('Enter your password').fill('Manager@123')
    await page.getByRole('button', { name: /Sign in securely/i }).click()

    await expect(
      page.getByRole('heading', { name: /Welcome, Davey/i }),
    ).toBeVisible()

    await page.route('**/api/manager/roster/', async (route) => {
      rosterRequests += 1

      if (!outage) {
        await route.continue()
        return
      }

      if (failure === 'network') {
        await route.abort('failed')
        return
      }

      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: 'Temporary roster test outage.',
        }),
      })
    })

    await page.getByRole('link', { name: /Manage roster/i }).click()

    const errorHeading = page.getByRole('heading', {
      name: /couldn't load this page/i,
    })
    const retryButton = page.getByRole('button', {
      name: /Try again/i,
    })

    await expect(errorHeading).toBeVisible()
    await expect(retryButton).toBeVisible()

    if (failure === 'server') {
      await expect(
        page.getByText('Temporary roster test outage.'),
      ).toBeVisible()
    } else {
      await expect(
        page.getByText(
          'The roster could not be loaded. Please try again.',
          { exact: true },
        ),
      ).toBeVisible()
    }

    // A retry during the outage must make another HTTP request,
    // then return to a usable error state.
    const requestsBeforeRetry = rosterRequests

    await retryButton.click()

    await expect.poll(
      () => rosterRequests,
    ).toBeGreaterThan(requestsBeforeRetry)

    await expect(errorHeading).toBeVisible()
    await expect(retryButton).toBeEnabled()

    // Once the service recovers, retry must load the real roster.
    outage = false

    const recoveredResponse = page.waitForResponse((response) => {
      return (
        new URL(response.url()).pathname === '/api/manager/roster/'
        && response.request().method() === 'GET'
        && response.status() === 200
      )
    })

    await retryButton.click()
    await recoveredResponse

    await expect(
      page.getByRole('heading', { name: /Roster & active five/i }),
    ).toBeVisible()

    await expect(
      page.getByRole('heading', { name: 'Every signed player' }),
    ).toBeVisible()

    await expect(errorHeading).toHaveCount(0)
    await expect(retryButton).toHaveCount(0)

    expect(pageErrors).toEqual([])
  })
}