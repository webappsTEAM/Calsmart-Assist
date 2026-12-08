import { test, expect, type Page } from '@playwright/test';
import { endSessionsAfterEach, liveTracks, openVoiceOptions, setup } from './voiceUatHelpers';

// Live dictation acceptance tests (V01–V24) against the local UAT stack. Groq and Google
// are MOCKED: these tests prove the application behaviour (capture, voice activity
// detection, segmentation, ordering, draft handling, quota handling, consent), not real
// recognition accuracy or provider latency, which need an authorised live UAT.
endSessionsAfterEach();

const input = (page: Page) => page.getByLabel('Consultation message input');
const mic = (page: Page) => page.getByRole('button', { name: 'Voice input', exact: true });
const stopButton = (page: Page) => page.getByRole('button', { name: 'Stop recording' });
// Stop only once the voice activity detector has heard the fake microphone.
async function speakThenStop(page: Page) {
  await expect(stopButton(page)).toBeVisible();
  await expect(page.getByText('Listening…', { exact: true })).toBeVisible({ timeout: 10000 });
  await page.waitForTimeout(400);
  await stopButton(page).click();
}
const tracksHandedOut = (page: Page) => page.evaluate(() => (window as unknown as { __tracks: unknown[] }).__tracks.length);

test('@speech-file live dictation: words appear while speaking, a pause continues, silence ends it (V01–V04, V07, V08, V10, V12, V21, V23)', async ({ page, request }, testInfo) => {
  const { s, calls } = await setup(page, request, testInfo, {
    // Short minimum segment so the 1 s pause in the fixture becomes a segment boundary.
    config: { segment: { min_seconds: 1.5, max_seconds: 20, overlap_ms: 300 } },
    transcribe: call => ({ body: { transcript: call.segment === '0' ? 'First sentence.' : 'Second sentence.', language: 'en' } }),
  });
  await input(page).fill('Typed:');
  const clicked = Date.now();
  await mic(page).click();
  await expect(stopButton(page)).toBeVisible();                                            // V01
  expect(Date.now() - clicked).toBeLessThan(3000);
  await expect(page.getByLabel('Microphone audio level')).toBeVisible();
  await expect(input(page)).toHaveValue('Typed: First sentence.', { timeout: 15000 });   // V02 progressive
  await expect(stopButton(page)).toBeVisible();                                            // still listening (V07)
  await expect(mic(page)).toBeVisible({ timeout: 20000 });                                // V08 auto stop, no click
  await expect(input(page)).toHaveValue('Typed: First sentence. Second sentence.');       // V10 order, V12 typed kept
  expect(calls.transcribe.map(c => c.segment)).toEqual(['0', '1']);
  expect(calls.transcribe.every(c => c.language === 'auto' && c.conversation === s.conversationId)).toBe(true);   // V04
  expect(new Set(calls.transcribe.map(c => c.recording)).size).toBe(1);
  expect(await liveTracks(page)).toBe(0);                                                  // microphone released
  await input(page).fill('Typed: First sentence. Second sentence, edited.');              // V03 editable
  await expect(page.getByRole('button', { name: 'Send message' })).toBeEnabled();
  expect(calls.other.filter(c => /messages|queue/.test(c))).toEqual([]);                   // V21 no consultation call
});

test('@silence-file silence only: stops by itself and sends nothing (V09)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, { config: { vad: { initial_silence_ms: 3000, end_silence_ms: 2500, pause_ms: 700, min_rms: 0.012, onset_ms: 150 } } });
  await input(page).fill('Typed draft');
  await mic(page).click();
  await expect(stopButton(page)).toBeVisible();
  await expect(page.getByText('No speech detected. Nothing was sent.')).toBeVisible({ timeout: 10000 });
  await expect(mic(page)).toBeVisible();
  expect(calls.transcribe).toHaveLength(0);
  await expect(input(page)).toHaveValue('Typed draft');
  expect(await liveTracks(page)).toBe(0);
});

test('automatic language: Tamil–English speech is kept as spoken and the detected language is shown (V04–V06)', async ({ page, request }, testInfo) => {
  const mixed = 'இந்த machine-ல downtime report வேணும்';
  const { calls } = await setup(page, request, testInfo, { transcribe: () => ({ body: { transcript: mixed, language: 'ta' } }) });
  await expect(page.getByRole('button', { name: 'Voice options' })).toHaveText('Auto');
  await mic(page).click();
  await speakThenStop(page);
  await expect(input(page)).toHaveValue(mixed);                                            // not translated
  await expect(page.getByRole('button', { name: 'Voice options' })).toHaveText('Auto · Tamil');
  expect(calls.transcribe[0].language).toBe('auto');
  // A manual language is only an optional preference.
  const panel = await openVoiceOptions(page);
  await panel.getByLabel('Voice language').selectOption('ml');
  await page.getByRole('button', { name: 'Close voice options' }).click();
  await mic(page).click();
  await speakThenStop(page);
  await expect.poll(() => calls.transcribe.length).toBe(2);
  expect(calls.transcribe[1].language).toBe('ml');
});

test('cancel restores the draft and releases the microphone (V13)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo);
  await input(page).fill('Keep me');
  await mic(page).click();
  await expect(stopButton(page)).toBeVisible();
  await page.waitForTimeout(800);
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(mic(page)).toBeVisible();
  await expect(input(page)).toHaveValue('Keep me');
  expect(calls.transcribe).toHaveLength(0);
  expect(await liveTracks(page)).toBe(0);
});

test('a conversation switch drops a late transcription (V14)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, { transcribe: () => ({ body: { transcript: 'stale words' }, delayMs: 2500 }) });
  await mic(page).click();
  await speakThenStop(page);
  await expect.poll(() => calls.transcribe.length).toBe(1);                                // request in flight
  await page.getByRole('button', { name: 'New Conversation' }).first().click();
  await page.waitForTimeout(3500);
  await expect(input(page)).toHaveValue('');
  await expect(page.getByText('stale words')).toHaveCount(0);
  expect(await liveTracks(page)).toBe(0);
});

for (const how of ['logout', 'unmount (tab change)'] as const) {
  test(`${how} while dictating releases the microphone (V15)`, async ({ page, request }, testInfo) => {
    await setup(page, request, testInfo);
    await mic(page).click();
    await expect(stopButton(page)).toBeVisible();
    expect(await liveTracks(page)).toBeGreaterThan(0);
    await page.locator('button', { has: page.locator('svg.lucide-chevron-down') }).first().click();
    if (how === 'logout') {
      await page.getByRole('button', { name: 'End Session & Reset Kiosk' }).click();
      await page.getByRole('button', { name: 'Logout Without Report' }).click();
    } else {
      await page.getByRole('button', { name: 'Product Showcase' }).click();
    }
    await expect(input(page)).toHaveCount(0);
    await expect.poll(() => liveTracks(page)).toBe(0);
  });
}

test('quota exhaustion keeps recognised words, stops, and blocks new recordings (V16)', async ({ page, request }, testInfo) => {
  const exhausted = { seconds_remaining: 0, requests_remaining: 0, minute_requests_remaining: 0, min_seconds_per_request: 10 };
  const { calls } = await setup(page, request, testInfo, {
    transcribe: () => ({ status: 429, body: { error: 'Voice transcription limit reached for now.', quota_exhausted: true, stt_quota: exhausted } }),
  });
  await input(page).fill('Typed');
  await mic(page).click();
  await speakThenStop(page);
  await expect(page.getByText(/Voice transcription limit reached for now/)).toBeVisible();
  await expect(input(page)).toHaveValue('Typed');
  const handedOut = await tracksHandedOut(page);
  await mic(page).click();                                                                 // no microphone, no request
  await expect(page.getByText(/Voice transcription limit reached for now/)).toBeVisible();
  expect(await tracksHandedOut(page)).toBe(handedOut);
  expect(calls.transcribe).toHaveLength(1);
});

test('no quota left at start: the microphone is not opened (V16)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, { config: { stt_quota: { seconds_remaining: 5, requests_remaining: 30, minute_requests_remaining: 5, min_seconds_per_request: 10 } } });
  await mic(page).click();
  await expect(page.getByText(/Voice transcription limit reached for now/)).toBeVisible();
  expect(await tracksHandedOut(page)).toBe(0);
  expect(calls.transcribe).toHaveLength(0);
});

const fakeVoices = () => {
  const w = window as unknown as Record<string, unknown> & { __spoken: string[] };
  w.__spoken = [];
  const voices = [{ voiceURI: 'gb-voice', name: 'English (UK)', lang: 'en-GB', default: true, localService: true }];
  Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
    getVoices: () => voices, speaking: false, cancel() {}, addEventListener() {}, removeEventListener() {},
    speak(u: { lang: string; onend?: () => void }) { w.__spoken.push(u.lang); setTimeout(() => u.onend?.(), 50); },
  } });
  w.SpeechSynthesisUtterance = class { text: string; voice: unknown = null; lang = ''; onend: unknown = null; onerror: unknown = null; constructor(t: string) { this.text = t; } };
};

test('browser reply voice: en-IN missing uses English (UK); a missing Tamil voice is explained and the mic still works (V17, V18)', async ({ page, request }, testInfo) => {
  await setup(page, request, testInfo, {
    initScript: fakeVoices,
    messages: [
      { id: 'b1b2c3d4-0000-4000-8000-000000000001', role: 'user', content: 'Status?' },
      { id: 'b1b2c3d4-0000-4000-8000-000000000002', role: 'assistant', content: 'The pump is running normally.' },
      { id: 'b1b2c3d4-0000-4000-8000-000000000003', role: 'user', content: 'தமிழில்?' },
      { id: 'b1b2c3d4-0000-4000-8000-000000000004', role: 'assistant', content: 'பம்ப் சரியாக இயங்குகிறது.' },
    ],
  });
  const panel = await openVoiceOptions(page);
  await panel.getByLabel(/Allow browser speech services/).check();
  await page.getByRole('button', { name: 'Close voice options' }).click();
  const speakButtons = page.getByRole('button', { name: 'Speak with browser' });
  await expect(speakButtons).toHaveCount(2);
  await speakButtons.nth(0).click();
  await expect.poll(() => page.evaluate(() => (window as unknown as { __spoken: string[] }).__spoken)).toEqual(['en-GB']);   // V17
  await speakButtons.nth(1).click();
  await expect(page.getByText(/No Tamil voice is installed in this browser/)).toBeVisible();
  await expect(page.getByRole('dialog', { name: 'Voice options panel' })).toBeVisible();   // choice offered
  await expect(mic(page)).toBeEnabled();                                                     // V18
  await page.getByLabel('Browser reply voice').selectOption('gb-voice');                     // explicit user choice
  await page.getByRole('button', { name: 'Close voice options' }).click();
  await speakButtons.nth(1).click();
  await expect.poll(() => page.evaluate(() => (window as unknown as { __spoken: string[] }).__spoken.length)).toBe(2);
});

const fakeRecognition = () => {
  type R = { onresult: ((e: unknown) => void) | null; onend: (() => void) | null; lang: string };
  // Replaces both names: current Chrome also exposes an unprefixed SpeechRecognition.
  const Fake = class {
    lang = ''; interimResults = false; continuous = false; onresult: R['onresult'] = null; onerror = null; onend: R['onend'] = null;
    private timers: ReturnType<typeof setTimeout>[] = [];
    start() {
      const r = (text: string, isFinal: boolean) => Object.assign([{ transcript: text }], { isFinal });
      (window as unknown as { __recognitionLang: string }).__recognitionLang = this.lang;
      this.timers.push(setTimeout(() => this.onresult?.({ resultIndex: 0, results: [r('pump', false)] }), 300));
      this.timers.push(setTimeout(() => this.onresult?.({ resultIndex: 0, results: [r('pump pressure', false)] }), 1500));
      this.timers.push(setTimeout(() => this.onresult?.({ resultIndex: 0, results: [r('pump pressure is low', true)] }), 2700));
    }
    stop() { this.timers.forEach(clearTimeout); this.onend?.(); }
    abort() { this.timers.forEach(clearTimeout); }
  };
  for (const name of ['SpeechRecognition', 'webkitSpeechRecognition']) Object.defineProperty(window, name, { configurable: true, writable: true, value: Fake });
};

test('instant browser recognition only after consent; interim words are replaced, never duplicated (V19)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, { initScript: fakeRecognition });
  const panel = await openVoiceOptions(page);
  await expect(panel.getByText(/Instant browser recognition/)).toHaveCount(0);           // not offered before consent
  await panel.getByLabel(/Allow browser speech services/).check();
  await panel.getByLabel(/Instant browser recognition/).check();
  await page.getByRole('button', { name: 'Close voice options' }).click();
  await input(page).fill('Note:');
  await mic(page).click();
  await expect(input(page)).toHaveValue('Note: pump');
  await expect(input(page)).toHaveValue('Note: pump pressure');
  await expect(input(page)).toHaveValue('Note: pump pressure is low');
  await stopButton(page).click();
  await expect(mic(page)).toBeVisible();
  await expect(input(page)).toHaveValue('Note: pump pressure is low');
  expect(calls.transcribe).toHaveLength(0);                                                 // audio not also sent to Groq
  expect(await tracksHandedOut(page)).toBe(0);                                              // app opened no recorder
});

test('browser without live recognition keeps server transcription (V20)', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, {
    initScript: () => { delete (window as unknown as Record<string, unknown>).webkitSpeechRecognition; delete (window as unknown as Record<string, unknown>).SpeechRecognition; },
  });
  const panel = await openVoiceOptions(page);
  await panel.getByLabel(/Allow browser speech services/).check();
  await expect(panel.getByText('Instant browser recognition is not supported in this browser; server transcription is used.')).toBeVisible();
  await page.getByRole('button', { name: 'Close voice options' }).click();
  await mic(page).click();
  await speakThenStop(page);
  await expect(input(page)).toHaveValue('synthetic speech');
  expect(calls.transcribe).toHaveLength(1);
});

test('@responsive mobile composer: controls fit and the recording strip stays on screen (V24)', async ({ page, request }, testInfo) => {
  await setup(page, request, testInfo);
  const width = page.viewportSize()!.width;
  for (const name of ['Voice options', 'Voice input', 'Send message']) {
    const box = await page.getByRole('button', { name, exact: true }).boundingBox();
    expect(box, name).not.toBeNull();
    expect(box!.x + box!.width, name).toBeLessThanOrEqual(width);
  }
  await mic(page).click();
  await expect(stopButton(page)).toBeVisible();
  const strip = await page.getByLabel('Voice recording').boundingBox();
  expect(strip!.x).toBeGreaterThanOrEqual(0);
  expect(strip!.x + strip!.width).toBeLessThanOrEqual(width);
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  const panel = await openVoiceOptions(page);
  const box = await panel.boundingBox();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(width);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
