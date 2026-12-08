import { defineConfig, devices } from '@playwright/test';

// B2: runs against the nginx-served production build (docker/nginx/nginx.conf + `npm run build` output)
// backed by a real Django backend. Start that stack first and set CALSMART_NGINX_URL.
const baseURL = process.env.CALSMART_NGINX_URL || 'http://127.0.0.1:8088';

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.nginx.ts',
  timeout: 90000,
  workers: 1,
  use: { baseURL, acceptDownloads: true },
  projects: [
    { name: 'chrome-desktop', use: { ...devices['Desktop Chrome'], channel: 'chrome' } },
    { name: 'firefox-desktop', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit-desktop', use: { ...devices['Desktop Safari'] } },
  ],
});
