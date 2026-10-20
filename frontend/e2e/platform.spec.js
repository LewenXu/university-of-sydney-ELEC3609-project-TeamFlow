import { expect, test } from '@playwright/test'


test('public team discovery and external weather are available', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Every club/i })).toBeVisible()
  const summary = await (await page.request.get('/api/home/')).json()
  await expect(page.locator('.team-card')).toHaveCount(summary.stats.teams)
  await expect(page.getByRole('heading', { name: /Plan with live Sydney weather/i })).toBeVisible()
  await expect(page.getByText(/Sydney, NSW|Weather temporarily unavailable/i)).toBeVisible({ timeout: 10_000 })
  await page.getByRole('link', { name: /Explore the league/i }).click()
  await expect(page.getByRole('heading', { name: /Find your club/i })).toBeVisible()
  await page.getByPlaceholder(/Search club/i).fill('Eels')
  await expect(page.getByRole('heading', { name: 'Eels' })).toBeVisible()
})

test('original manager identity reaches roster tools', async ({ page }) => {
  await page.goto('/login')
  await page.getByPlaceholder(/you@example.com/i).fill('12345')
  await page.getByPlaceholder('Enter your password').fill('Manager@123')
  await page.getByRole('button', { name: /Sign in securely/i }).click()
  await expect(page.getByRole('heading', { name: /Welcome, Davey/i })).toBeVisible()
  await page.getByRole('link', { name: /Manage roster/i }).click()
  await expect(page.getByRole('heading', { name: /Roster & active five/i })).toBeVisible()
})

test('administrator uses isolated control centre', async ({ page }) => {
  await page.goto('/control/login')
  await page.getByLabel('Administrator email').fill('admin@teamflow.demo')
  await page.getByLabel('Password').fill('Admin@12345')
  await page.getByRole('button', { name: /Enter control centre/i }).click()
  await expect(page.getByRole('heading', { name: 'Operations overview' })).toBeVisible()
  await page.getByRole('link', { name: 'Team management' }).click()
  await expect(page.getByText('All teams')).toBeVisible()
})

test('homepage reports an API failure and supports retry', async ({ page }) => {
  await page.route('**/api/home/', async (route) => {
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Temporary test outage.' }) })
  })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /couldn't load this page/i })).toBeVisible()
  await expect(page.getByText('Temporary test outage.')).toBeVisible()

  await page.unroute('**/api/home/')
  await page.getByRole('button', { name: /Try again/i }).click()
  await expect(page.getByRole('heading', { name: /Every club/i })).toBeVisible()
})

test('weather failure can be retried without reloading the homepage', async ({ page }) => {
  let outage = true
  let weatherRequests = 0
  let mainFrameNavigations = 0

  page.on('framenavigated', (frame) => {
    if (frame === page.mainFrame()) mainFrameNavigations += 1
  })

  await page.route('**/api/weather/', async (route) => {
    weatherRequests += 1

    if (outage) {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          detail: 'Weather provider unavailable.',
        }),
      })
      return
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        available: true,
        cached: false,
        stale: false,
        location: 'Sydney, NSW',
        current: {
          temperature_2m: 21,
          apparent_temperature: 20,
          precipitation: 0,
          wind_speed_10m: 12,
        },
        units: {
          temperature_2m: '\u00b0C',
          apparent_temperature: '\u00b0C',
          precipitation: 'mm',
          wind_speed_10m: 'km/h',
        },
      }),
    })
  })

  await page.goto('/')

  const weatherSection = page.getByRole('region', {
    name: 'Plan with live Sydney weather',
  })
  const unavailable = weatherSection.getByText(
    'Weather temporarily unavailable',
    { exact: true },
  )
  const retryButton = weatherSection.getByRole('button', {
    name: /Retry weather/i,
  })

  await expect(unavailable).toBeVisible()
  await expect(retryButton).toBeEnabled()

  const navigationsBeforeRetry = mainFrameNavigations
  const requestsBeforeFailedRetry = weatherRequests

  // A continuing outage must remain recoverable after another real request.
  await retryButton.click()

  await expect.poll(
    () => weatherRequests,
  ).toBeGreaterThan(requestsBeforeFailedRetry)

  await expect(unavailable).toBeVisible()
  await expect(retryButton).toBeEnabled()

  // Recovery is controlled by the test phase, not the initial request count.
  const requestsBeforeRecovery = weatherRequests
  outage = false

  const recoveredResponse = page.waitForResponse((response) => {
    return (
      new URL(response.url()).pathname === '/api/weather/'
      && response.request().method() === 'GET'
      && response.status() === 200
    )
  })

  await retryButton.click()
  await recoveredResponse

  await expect(
    weatherSection.getByText('Sydney, NSW', { exact: true }),
  ).toBeVisible()
  await expect(
    weatherSection.getByText('21\u00b0C', { exact: true }),
  ).toBeVisible()
  await expect(unavailable).toHaveCount(0)

  expect(weatherRequests).toBeGreaterThan(requestsBeforeRecovery)
  expect(mainFrameNavigations).toBe(navigationsBeforeRetry)
})

test('administrator announcement modal is keyboard accessible and CRUD works', async ({ page, browserName }) => {
  const title = `Browser audit ${browserName} ${Date.now()}`
  await page.goto('/control/login')
  await page.getByLabel('Administrator email').fill('admin@teamflow.demo')
  await page.getByLabel('Password').fill('Admin@12345')
  await page.getByRole('button', { name: /Enter control centre/i }).click()
  await page.getByRole('link', { name: 'Announcements' }).click()

  const openButton = page.getByRole('button', { name: /New announcement/i })
  await openButton.click()
  await expect(page.getByRole('dialog', { name: 'New announcement' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(openButton).toBeFocused()

  await openButton.click()
  const dialog = page.getByRole('dialog', { name: 'New announcement' })
  await dialog.getByLabel('Headline').fill(title)
  await dialog.getByLabel('Message').fill('Created and removed by the cross-browser rubric test.')
  await dialog.getByRole('button', { name: /Save draft/i }).click()
  await expect(page.getByText('Draft saved.')).toBeVisible()
  await page.getByRole('button', { name: 'Drafts' }).click()

  const card = page.locator('.announcement-admin-card').filter({ hasText: title })
  await expect(card).toBeVisible()
  page.once('dialog', (confirmation) => confirmation.accept())
  await card.getByRole('button', { name: /Delete/i }).click()
  await expect(page.getByText('Announcement deleted.')).toBeVisible()
  await expect(card).toHaveCount(0)
})
