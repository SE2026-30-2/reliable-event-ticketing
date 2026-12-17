import { defineConfig } from '@playwright/test';

// BATCH-08 offline scanner page checks with route-mocked ticketing API (no backend, no shared database). Browsers: Edge (Chromium), Firefox, WebKit.
// Desktop browsers only: this is NOT Android/iOS device evidence.
const which = (process.env.B08_BROWSERS || 'edge').split(',');
const projects = {
  edge: { name: 'edge', use: { channel: 'msedge' } },
  firefox: { name: 'firefox', use: { browserName: 'firefox' } },
  webkit: { name: 'webkit', use: { browserName: 'webkit' } },
};
export default defineConfig({
  testDir: './tests', testMatch: /batch08-offline-scanner\.spec\.mjs/, workers: 1, timeout: 60000, outputDir: 'tmp/batch08-results',
  reporter: [['list'], ['json', { outputFile: 'tmp/batch08-results.json' }]],
  use: { baseURL: 'http://localhost:5189', headless: true, viewport: { width: 1280, height: 900 }, screenshot: 'only-on-failure' },
  projects: which.map((n) => projects[n]),
  webServer: { command: 'npm run dev -- --host localhost --port 5189 --strictPort', url: 'http://localhost:5189', reuseExistingServer: true },
});
