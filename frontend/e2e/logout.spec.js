import { expect, test } from '@playwright/test'


const accounts = [
  {
    role: 'supporter',
    identifier: 'fan@teamflow.demo',
    password: 'Fan@12345',
    loginPath: '/login',
  },
  {
    role: 'administrator',
    identifier: 'admin@teamflow.demo',
    password: 'Admin@12345',
    loginPath: '/control/login',
  },
]

async function signIn(page, account) {
  await page.goto(account.loginPath)

  if (account.role === 'administrator') {
    await page.getByLabel('Administrator email').fill(account.identifier)
    await page.getByLabel('Password').fill(account.password)
    await page.getByRole('button', {
      name: /Enter control centre/i,
    }).click()
    await expect(page.getByRole('heading', {
      name: 'Operations overview',
    })).toBeVisible()
  } else {
    await page.getByPlaceholder(/you@example.com/i).fill(account.identifier)
    await page.getByPlaceholder('Enter your password').fill(account.password)
    await page.getByRole('button', {
      name: /Sign in securely/i,
    }).click()
  }

  await expect(page.getByRole('button', {
    name: 'Sign out',
    exact: true,
  })).toBeVisible()
}

for (const account of accounts) {
  for (const failure of ['network', 'server']) {
    test(
      `${account.role} can retry logout after ${failure} failure`,
      async ({ page }) => {
        const pageErrors = []
        page.on('pageerror', (error) => pageErrors.push(error.message))

        await signIn(page, account)

        await page.route('**/api/auth/logout/', async (route) => {
          if (failure === 'network') {
            await route.abort('failed')
          } else {
            await route.fulfill({
              status: 503,
              contentType: 'application/json',
              body: JSON.stringify({
                detail: 'Temporary logout failure.',
              }),
            })
          }
        })

        const signOut = page.getByRole('button', {
          name: 'Sign out',
          exact: true,
        })

        await signOut.click()

        await expect(page.getByRole('alert').filter({
          hasText: 'Sign out could not be confirmed.',
        })).toBeVisible()

        await expect(signOut).toBeEnabled()

        // The intercepted request never reached the backend.
        // Its existing session should still be usable.
        const stillAuthenticated = await page.request.get('/api/auth/me/')
        expect(stillAuthenticated.status()).toBe(200)

        await page.reload()

        await expect(page.getByRole('button', {
          name: 'Sign out',
          exact: true,
        })).toBeVisible()

        await page.unroute('**/api/auth/logout/')

        const logoutResponse = page.waitForResponse((response) => (
          response.url().endsWith('/api/auth/logout/')
          && response.request().method() === 'POST'
        ))

        await page.getByRole('button', {
          name: 'Sign out',
          exact: true,
        }).click()

        expect((await logoutResponse).status()).toBe(205)

        if (account.role === 'administrator') {
          await expect(page).toHaveURL(/\/control\/login\/?$/)
        } else {
          await expect(page.getByRole('link', {
            name: 'Sign in',
            exact: true,
          })).toBeVisible()
        }

        const signedOut = await page.request.get('/api/auth/me/')
        expect(signedOut.status()).toBe(401)

        await page.reload()

        if (account.role === 'administrator') {
          await expect(page.getByRole('button', {
            name: /Enter control centre/i,
          })).toBeVisible()
        } else {
          await expect(page.getByRole('link', {
            name: 'Sign in',
            exact: true,
          })).toBeVisible()
        }

        expect(pageErrors).toEqual([])
      },
    )
  }
}