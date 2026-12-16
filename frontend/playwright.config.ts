import { defineConfig } from '@playwright/test'

const url = 'http://127.0.0.1:5190'

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: url,
    channel: process.env.RESEARCHMIND_TEST_BROWSER || undefined,
  },
  webServer: {
    command: 'npm run dev -- --port 5190',
    url,
    reuseExistingServer: false,
  },
})
