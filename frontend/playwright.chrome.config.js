import { defineConfig, devices } from '@playwright/test'
import baseConfig from './playwright.config.js'


// Exercise the installed Google Chrome binary separately so the Chromium and
// Firefox evidence from the default suite remains available.
export default defineConfig({
  ...baseConfig,
  outputDir: './test-results-chrome',
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-chrome-report' }]],
  projects: [
    { name: 'chrome', use: { ...devices['Desktop Chrome'], channel: 'chrome' } },
  ],
})
