import { defineConfig } from '@playwright/test';

// BATCH-02 live Web regression. Requires the local runtime (scripts/start-local.ps1) and
// SEED_USER_PASSWORD / SEED_ORGANIZER_PASSWORD / SEED_ADMIN_PASSWORD in the environment.
export default defineConfig({
  testDir: './tests', testMatch: /batch02-.*\.live\.spec\.mjs/, workers: 1, timeout: 60000,
  outputDir: 'tmp/batch02-results',
  reporter: [['list'], ['json', { outputFile: 'tmp/batch02-results.json' }]],
  use: {
    baseURL: 'http://localhost:5173', headless: true, viewport: { width: 1280, height: 900 },
    channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
    screenshot: 'only-on-failure',
  },
  webServer: { command: 'npm run dev -- --host localhost --port 5173 --strictPort', url: 'http://localhost:5173', reuseExistingServer: true },
});
