import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.pw.ts',
  timeout: 60000,
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:5182' },
  projects: [
    { name: 'chrome-desktop', use: { ...devices['Desktop Chrome'], channel: 'chrome', launchOptions: { args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] } } },
    { name: 'chrome-mobile-viewport', use: { ...devices['Pixel 7'], channel: 'chrome', launchOptions: { args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] } } },
    { name: 'firefox-desktop', use: { ...devices['Desktop Firefox'],
      launchOptions: { firefoxUserPrefs: { 'media.navigator.streams.fake': true, 'media.navigator.permission.disabled': true } } } },
    { name: 'webkit-desktop', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: { command: 'npm run dev -- --host 127.0.0.1 --port 5182', url: 'http://127.0.0.1:5182', reuseExistingServer: false, timeout: 60000 },
});
