import { defineConfig } from '@playwright/test';

// BATCH-08 LIVE integration acceptance against the isolated stack (scripts/qa-b08-live.ps1 up): real NGINX + production frontend build, real
// Identity/Ticketing/Audit services, PostgreSQL and Kafka. NO API mocks. Explicit opt-in: B08_LIVE=1. Desktop browsers only (not device evidence).
const which = (process.env.B08_BROWSERS || 'edge').split(',');
const all = { edge: { name: 'edge', use: { channel: 'msedge' } }, firefox: { name: 'firefox', use: { browserName: 'firefox' } }, webkit: { name: 'webkit', use: { browserName: 'webkit' } } };
export default defineConfig({
  testDir: './tests', testMatch: /batch08-(live|outage|lab)\.live\.spec\.mjs/, workers: 1, timeout: 180000, outputDir: 'tmp/b08-live-results',
  reporter: [['list'], ['json', { outputFile: 'tmp/b08-live-results.json' }]],
  use: { baseURL: process.env.B08_TARGET === 'dev' ? 'http://localhost:5173' : 'http://localhost:56173', headless: true, viewport: { width: 1280, height: 900 }, screenshot: 'only-on-failure', trace: 'off' },
  projects: which.map((n) => all[n]),
});
