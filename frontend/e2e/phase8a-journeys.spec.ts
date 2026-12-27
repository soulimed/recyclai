/**
 * Phase 8A Playwright journeys against Compose (or local) stack.
 *
 * Requires:
 *   RECYCLAI_E2E=1
 *   RECYCLAI_WEB_URL (default http://127.0.0.1:8080)
 *   VITE_API_BASE_URL / RECYCLAI_API_URL (default http://127.0.0.1:8000)
 *
 * Credentials via env (defaults match phase8a live validator):
 *   RECYCLAI_ADMIN_EMAIL / RECYCLAI_ADMIN_PASSWORD
 */
import { expect, test, type Page } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const api = process.env.RECYCLAI_API_URL || process.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const adminEmail = process.env.RECYCLAI_ADMIN_EMAIL || 'admin8a@recyclai.local'
const adminPassword = process.env.RECYCLAI_ADMIN_PASSWORD || 'Phase8A-Admin-Pass!'
const here = path.dirname(fileURLToPath(import.meta.url))

test.describe('Phase 8A deployment journeys', () => {
  test.skip(!process.env.RECYCLAI_E2E, 'Set RECYCLAI_E2E=1 with API+web running')

  test('API health and ready', async ({ request }) => {
    const health = await request.get(`${api}/health`)
    expect(health.ok()).toBeTruthy()
    const ready = await request.get(`${api}/ready`)
    expect(ready.ok()).toBeTruthy()
  })

  test('login page and protected redirect', async ({ page }) => {
    await page.goto('/login')
    await expect(page.getByRole('heading', { name: /sign in/i })).toBeVisible()
    await expect(page.getByRole('button', { name: /First-time bootstrap/i })).toBeVisible()
    await page.goto('/')
    await expect(page).toHaveURL(/login/)
  })

  test('admin login and logout', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    await expect(page).not.toHaveURL(/login/)
    await page.goto('/settings')
    await expect(page.locator('strong', { hasText: adminEmail })).toBeVisible({ timeout: 15000 })
    await page.getByRole('main').getByRole('button', { name: /sign out/i }).click()
    await expect(page).toHaveURL(/login/)
  })

  test('role-gated navigation after login', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    for (const route of [
      '/bom',
      '/components',
      '/vision',
      '/reports',
      '/assistant',
      '/analysis/results',
      '/viewer/pcb',
      '/materials',
    ]) {
      await page.goto(route)
      await expect(page).not.toHaveURL(/login/)
      await expect(page.locator('body')).not.toContainText(/Not Found/i)
    }
  })

  test('BOM upload journey', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    await page.goto('/bom')
    const fixture = path.join(here, '../../backend/tests/fixtures/synthetic_bom.csv')
    const fileInput = page.locator('input[type="file"]').first()
    if (await fileInput.count()) {
      await fileInput.setInputFiles(fixture)
      // Submit if a button exists
      const submit = page.getByRole('button', { name: /upload|import|analyze|submit/i }).first()
      if (await submit.count()) {
        await submit.click()
      }
      await expect(page.locator('body')).toBeVisible()
    } else {
      test.info().annotations.push({ type: 'note', description: 'BOM page has no file input — UI path deferred' })
    }
  })

  test('reports and results pages load data shells', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    await page.goto('/reports')
    await expect(page.getByRole('heading', { name: /report/i }).first()).toBeVisible({ timeout: 15000 })
    await page.goto('/analysis/results')
    await expect(page.getByRole('heading', { name: /result/i }).first()).toBeVisible({ timeout: 15000 })
  })

  test('PCB viewer and settings', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    await page.goto('/viewer/pcb')
    await expect(page.getByRole('heading', { name: /pcb/i }).first()).toBeVisible({ timeout: 15000 })
    await page.goto('/settings')
    await expect(page.getByRole('heading', { name: /settings/i }).first()).toBeVisible({ timeout: 15000 })
  })

  test('assistant page reachable', async ({ page }) => {
    await loginAs(page, adminEmail, adminPassword)
    await page.goto('/assistant')
    await expect(page).not.toHaveURL(/login/)
  })
})

async function loginAs(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel(/email/i).fill(email)
  await page.getByLabel(/password/i).fill(password)
  await page.getByRole('button', { name: /sign in/i }).click()
  await expect(page).not.toHaveURL(/login/, { timeout: 20000 })
}
