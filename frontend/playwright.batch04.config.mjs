import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests', testMatch: /batch04-(web|bundle|journey)\.live\.spec\.mjs/, workers: 1, timeout: 90000,
  outputDir: 'tmp/batch04-results',
  reporter: [['list'], ['json', { outputFile: 'tmp/batch04-results.json' }]],
  use: { baseURL: 'http://localhost:5173', channel: 'msedge', headless: true, viewport: { width: 1440, height: 900 }, screenshot: 'only-on-failure' },
  webServer: { command: 'npm run dev -- --host localhost --port 5173 --strictPort', url: 'http://localhost:5173', reuseExistingServer: true },
});
