import { expect, test } from '@playwright/test'

test.use({ timezoneId: 'America/New_York' })

const conditions = {
  available: true,
  cached: true,
  stale: false,
  provider: 'Open-Meteo',
  location: 'Sydney, NSW',
  observed_at: '2026-10-24T12:00:00+11:00',
  fetched_at: '2026-10-24T01:01:00Z',
  expires_at: '2026-10-24T01:31:00Z',
  current: { time: '2026-10-24T12:00', temperature_2m: 21, apparent_temperature: 20, precipitation: 0, wind_speed_10m: 12 },
  units: { temperature_2m: '°C', apparent_temperature: '°C', precipitation: 'mm', wind_speed_10m: 'km/h' },
  attribution: { label: 'Weather data by Open-Meteo', url: 'https://open-meteo.com/' },
}

const weatherRegion = (page) => page.getByRole('region', { name: 'Plan with live Sydney weather' })

test('cached weather shows observation time in Sydney and provider attribution', async ({ page }, testInfo) => {
  await page.route('**/api/weather/', route => route.fulfill({ json: conditions }))
  await page.goto('/')
  const region = weatherRegion(page)
  await expect(region.getByText('21°C', { exact: true })).toBeVisible()
  await expect(region.getByText('Cached current conditions', { exact: true })).toBeVisible()
  await expect(region.locator('time')).toHaveAttribute('datetime', conditions.observed_at)
  await expect(region.locator('time')).toContainText('24 Oct 2026')
  await expect(region.locator('time')).toContainText('12:00')
  await expect(region.getByRole('link', { name: conditions.attribution.label })).toHaveAttribute('href', conditions.attribution.url)
  await page.screenshot({ path: testInfo.outputPath('cached-weather.png'), fullPage: true })
})

for (const failure of ['server', 'network']) {
  test(`stale weather remains visible through ${failure} failure and recovers without navigation`, async ({ page }, testInfo) => {
    let phase = 'stale'
    let weatherReads = 0
    let homeReads = 0
    let navigations = 0
    page.on('framenavigated', frame => { if (frame === page.mainFrame()) navigations += 1 })
    page.on('request', request => { if (new URL(request.url()).pathname === '/api/home/') homeReads += 1 })
    await page.route('**/api/weather/', async route => {
      weatherReads += 1
      if (phase === 'outage') {
        if (failure === 'network') return route.abort('failed')
        return route.fulfill({ status: 503, json: { detail: 'Weather unavailable.' } })
      }
      await route.fulfill({ json: {
        ...conditions,
        stale: phase === 'stale',
        cached: phase === 'stale',
        current: { ...conditions.current, temperature_2m: phase === 'stale' ? 21 : 23 },
      } })
    })
    await page.goto('/')
    const region = weatherRegion(page)
    await expect(region.getByText('Last known conditions · provider refresh pending', { exact: true })).toBeVisible()
    const beforeNavigation = navigations
    const beforeHome = homeReads
    const beforeWeather = weatherReads
    phase = 'outage'
    await region.getByRole('button', { name: 'Retry weather', exact: true }).click()
    await expect.poll(() => weatherReads).toBeGreaterThan(beforeWeather)
    await expect(region).toHaveAttribute('aria-busy', 'false')
    await expect(region.getByText('21°C', { exact: true })).toBeVisible()
    await expect(region.locator('time')).toHaveAttribute('datetime', conditions.observed_at)
    await expect(region.getByRole('button', { name: 'Retry weather', exact: true })).toBeEnabled()
    await page.screenshot({ path: testInfo.outputPath(`stale-weather-${failure}.png`), fullPage: true })
    phase = 'recovered'
    await region.getByRole('button', { name: 'Retry weather', exact: true }).click()
    await expect(region.getByText('23°C', { exact: true })).toBeVisible()
    await expect(region.getByText('Fresh provider response', { exact: true })).toBeVisible()
    await expect(region.getByRole('button', { name: 'Retry weather', exact: true })).toHaveCount(0)
    expect(navigations).toBe(beforeNavigation)
    expect(homeReads).toBe(beforeHome)
  })
}

test('delayed weather does not block home data or team navigation', async ({ page }) => {
  let release
  const gate = new Promise(resolve => { release = resolve })
  await page.route('**/api/weather/', async route => {
    await gate
    await route.fulfill({ json: conditions })
  })
  try {
    await page.goto('/')
    await expect(page.getByRole('heading', { name: /Every club/i })).toBeVisible()
    await expect(weatherRegion(page).getByRole('status')).toHaveText('Loading current conditions…')
    await page.getByRole('link', { name: 'Explore the league', exact: true }).click()
    await expect(page.getByRole('heading', { name: /Find your club/i })).toBeVisible()
  } finally {
    release()
  }
})

test('a safe unavailable response can be retried while club discovery remains usable', async ({ page }) => {
  let unavailable = true
  await page.route('**/api/weather/', route => route.fulfill({ json: unavailable
    ? { available: false, message: 'Match-day weather is temporarily unavailable.' }
    : conditions,
  }))
  await page.goto('/')
  const region = weatherRegion(page)
  await expect(region.getByText('Weather temporarily unavailable', { exact: true })).toBeVisible()
  await expect(page.locator('.team-card').first()).toBeVisible()
  unavailable = false
  await region.getByRole('button', { name: 'Retry weather', exact: true }).click()
  await expect(region.getByText('21°C', { exact: true })).toBeVisible()
})
