import { fileURLToPath } from 'node:url';
import { defineConfig, devices } from '@playwright/test';

// Local voice UAT against docker/uat/docker-compose.voice-uat.yml (http://localhost:8090).
// Fake microphone input; provider endpoints are mocked inside the tests.
//
// Chrome's default fake microphone is a short beep every 0.5 s. Tests that need real
// pauses or silence feed a WAV file instead (played once, then silence):
//   @speech-file  -> e2e/fixtures/dictation-speech.wav (speech, 1 s pause, speech, 9 s silence)
//   @silence-file -> e2e/fixtures/dictation-silence.wav (faint hiss only)
const media = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'];
const wav = (name: string) => `--use-file-for-fake-audio-capture=${fileURLToPath(new URL(`./e2e/fixtures/${name}`, import.meta.url))}%noloop`;
const fileTests = /@speech-file|@silence-file|@responsive/;
export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.voiceuat.ts',
  timeout: 120000,
  workers: 1,
  use: { baseURL: process.env.CALSMART_UAT_URL || 'http://localhost:8090' },
  projects: [
    { name: 'chrome-desktop', grepInvert: fileTests, use: { ...devices['Desktop Chrome'], channel: 'chrome', launchOptions: { args: media } } },
    { name: 'firefox-desktop', grepInvert: fileTests, use: { ...devices['Desktop Firefox'], launchOptions: { firefoxUserPrefs: { 'media.navigator.streams.fake': true, 'media.navigator.permission.disabled': true } } } },
    { name: 'chrome-speech-file', grep: /@speech-file/, use: { ...devices['Desktop Chrome'], channel: 'chrome', launchOptions: { args: [...media, wav('dictation-speech.wav')] } } },
    { name: 'chrome-silence-file', grep: /@silence-file/, use: { ...devices['Desktop Chrome'], channel: 'chrome', launchOptions: { args: [...media, wav('dictation-silence.wav')] } } },
    { name: 'chrome-mobile', grep: /@responsive/, use: { ...devices['Pixel 7'], channel: 'chrome', launchOptions: { args: media } } },
  ],
});
