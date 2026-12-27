/**
 * Phase 7C Playwright critical journeys.
 *
 * Run only when servers are up and RECYCLAI_E2E=1:
 *   npx playwright test
 *
 * These tests never invent scientific data; they exercise UI auth and navigation.
 */
import { expect, test } from '@playwright/test'

const api = process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

test.describe('RECYCLAI critical journeys', () => {
  test.skip(!process.env.RECYCLAI_E2E, 'Set RECYCLAI_E2E=1 with API+web running')

  test('health endpoint is reachable', async ({ request }) => {
    const res = await request.get(`${api}/health`)
    expect(res.ok()).toBeTruthy()
  })

  test('login page renders', async ({ page }) => {
    await page.goto('/login')
    await expect(page.getByRole('heading', { name: /sign in/i })).toBeVisible()
    await expect(page.getByRole('button', { name: /First-time bootstrap/i })).toBeVisible()
  })

  test('protected route redirects to login', async ({ page }) => {
    await page.goto('/')
    await expect(page).toHaveURL(/login/)
  })
})
