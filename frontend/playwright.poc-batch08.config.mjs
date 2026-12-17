import { defineConfig } from '@playwright/test';
// BATCH-08 isolated PoC (scratch). Local static server on 127.0.0.1:47081 only; Edge (system) because Playwright chromium 1248 is not installed.
export default defineConfig({
  testDir: './tests/poc-batch08', testMatch: /.*\.spec\.mjs/, workers: 1, timeout: 120000, retries: 0,
  outputDir: 'tmp/poc-batch08-results',
  reporter: [['list'], ['json', { outputFile: 'tmp/poc-batch08-results.json' }]],
  use: { baseURL: 'http://127.0.0.1:47081', headless: true },
  projects: (process.env.B08_BROWSERS || 'edge').split(',').map((n) => ({ edge: { name: 'edge', use: { channel: 'msedge' } }, firefox: { name: 'firefox', use: { browserName: 'firefox' } }, webkit: { name: 'webkit', use: { browserName: 'webkit' } } }[n])),
  webServer: { command: 'node tests/poc-batch08/prepare-dist.mjs && node tests/poc-batch08/server.mjs 47081', url: 'http://127.0.0.1:47081/lab/lab.html', reuseExistingServer: false, timeout: 120000 },
});
