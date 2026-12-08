import { test, expect } from '@playwright/test';

test('real MediaRecorder preserves the typed draft and never auto-sends', async ({ page, context }, testInfo) => {
  const conversation = '19e7bdaa-d91f-4e63-988f-e0f527309530';
  const session = 'd7d0c5ba-d2f9-42a6-8460-584b06f15434';
  const token = '999d39fe-2b23-4f77-98f8-97f30920533f';
  // Firefox's Playwright permission API does not support microphone; its project
  // uses fake-media and permission-disabled preferences instead.
  if (testInfo.project.name !== 'firefox-desktop') await context.grantPermissions(['microphone']);
  await page.addInitScript(({ conversation, session, token }) => {
    localStorage.setItem('caldim_active_visitor', JSON.stringify({ id: 'visitor', full_name: 'Test Visitor', company_name: 'Test', industry: 'Manufacturing', designation: 'Engineer', visitor_mode: 'anonymous' }));
    localStorage.setItem('caldim_active_session', JSON.stringify({ id: session, session_token: token, is_active: true, expo_event_name: 'Test' }));
    localStorage.setItem('caldim_active_conversation_id', conversation);
    localStorage.setItem('caldim_active_tab', 'consultation');
  }, { conversation, session, token });
  let transcriptions = 0;
  let sends = 0;
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    let body: unknown = {};
    if (url.pathname.endsWith('/voice/config/')) body = { enabled: true, browser_fallback_enabled: true, max_seconds: 30, max_bytes: 5242880 };
    else if (url.pathname.endsWith('/voice/transcribe/')) { transcriptions++; body = { transcript: 'synthetic speech' }; }
    else if (url.pathname.endsWith('/messages/') && route.request().method() === 'POST') { sends++; body = {}; }
    else if (url.pathname.endsWith('/messages/') || url.pathname.endsWith('/documents/') || url.pathname.endsWith('/products/')) body = [];
    else if (url.pathname.endsWith('/conversations/')) body = { results: [], count: 0, page: 1, has_more: false };
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) });
  });
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  const input = page.getByLabel('Consultation message input');
  await expect(input).toBeVisible();
  await input.fill('Existing draft');
  const supported = await page.evaluate(() => Boolean(window.isSecureContext && typeof navigator.mediaDevices?.getUserMedia === 'function' && (typeof window.MediaRecorder === 'function' || typeof window.AudioContext?.prototype?.createScriptProcessor === 'function')));
  testInfo.annotations.push({ type: 'media-recording', description: supported ? 'supported' : 'unsupported-fallback' });
  const capabilities = await page.evaluate(() => ({ secure: window.isSecureContext, getUserMedia: typeof navigator.mediaDevices?.getUserMedia, mediaRecorder: typeof window.MediaRecorder }));
  console.log(`[${testInfo.project.name}] media-recording: ${supported ? 'supported' : 'unsupported-fallback'} ${JSON.stringify(capabilities)}`);
  await page.getByRole('button', { name: 'Voice input', exact: true }).click();
  if (!supported) {
    await expect(page.getByText(/Microphone recording requires a secure origin and a supported browser/)).toBeVisible();
    await expect(input).toHaveValue('Existing draft');
    expect(transcriptions).toBe(0);
    expect(sends).toBe(0);
    return;
  }
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible();
  // Stop once voice activity detection has heard the fake microphone (silence is never sent).
  await expect(page.getByText('Listening…', { exact: true })).toBeVisible({ timeout: 10000 });
  await page.getByRole('button', { name: 'Stop recording' }).click();
  await expect(input).toHaveValue('Existing draft synthetic speech');
  expect(transcriptions).toBe(1);
  expect(sends).toBe(0);
  await page.getByRole('button', { name: 'Voice input', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(input).toHaveValue('Existing draft synthetic speech');
  expect(transcriptions).toBe(1);
  await page.getByRole('button', { name: 'Voice options' }).click();
  const fallback = page.getByLabel(/Allow browser speech services/);
  await expect(fallback).not.toBeChecked();
  await expect(page.getByText(/Instant browser recognition/)).toHaveCount(0);
  await fallback.check();
  await expect(page.getByText(/Instant browser recognition/).first()).toBeVisible();
  const autoplay = page.getByLabel(/Automatically speak responses/);
  await expect(autoplay).not.toBeChecked();
  await page.getByRole('button', { name: 'Close voice options' }).click();
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect.poll(() => sends).toBe(1);
});
