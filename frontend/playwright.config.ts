import { defineConfig, devices } from '@playwright/test'

const web = process.env.RECYCLAI_WEB_URL || 'http://127.0.0.1:8080'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [
    ['list'],
    ['json', { outputFile: '../qa-reports/e2e/playwright-results.json' }],
    ['html', { outputFolder: '../qa-reports/e2e/playwright-report', open: 'never' }],
  ],
  use: {
    baseURL: web,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  outputDir: '../qa-reports/e2e/test-results',
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
