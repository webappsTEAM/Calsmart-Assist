import { test, expect } from '@playwright/test';
import { MSG_A, MSG_B, audible, audioCount, canPlay, closeVoiceOptions, controlsFor, endSessionsAfterEach, openVoiceOptions, setup } from './voiceUatHelpers';

// Local voice UAT (docker/uat/docker-compose.voice-uat.yml): real nginx build, real
// backend (VOICE_ENABLED=true, PostgreSQL, Redis) and a real visitor session.
// The two provider-backed endpoints (transcribe, synthesize) are MOCKED here, so no
// Groq or Google request is made. This does not prove real provider behaviour.
//
// Playwright's Firefox on the Windows test host never starts any <audio> (MP3 or WAV:
// play() stays pending at readyState 1), so assertions that need audible playback run in
// Chrome only; Firefox still covers recording, transcripts, cancellation of pending
// speech requests, error handling and fallback consent.
endSessionsAfterEach();

test('voice input and output against the local UAT stack (providers mocked)', async ({ page, request }, testInfo) => {
  const { s, calls } = await setup(page, request, testInfo, { serverSpeech: true });
  const input = page.getByLabel('Consultation message input');
  const mic = page.getByRole('button', { name: 'Voice input', exact: true });

  // --- Input: permission, recording timer, level meter, stop, transcript into the input.
  await expect(mic).toBeEnabled();
  await input.fill('Draft:');
  await mic.click();
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible();
  const timer = page.getByRole('status', { name: 'Recording time' });
  await expect(timer).toHaveText(/^0:\d\d$/);
  await expect(page.getByLabel('Microphone audio level')).toBeVisible();
  await page.waitForTimeout(1500);
  await expect(timer).toHaveText(/^0:0[1-9]$/);
  await page.getByRole('button', { name: 'Stop recording' }).click();
  await expect(input).toHaveValue('Draft: synthetic speech');
  expect(calls.transcribe).toHaveLength(1);
  expect(calls.transcribe[0].conversation).toBe(s.conversationId);
  expect(calls.transcribe[0].bytes).toBeGreaterThan(500);
  await input.fill('Draft: synthetic speech, edited');           // transcript stays editable
  await expect(input).toHaveValue('Draft: synthetic speech, edited');

  // Cancel discards the recording and releases the microphone.
  await mic.click();
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(mic).toBeVisible();
  expect(calls.transcribe).toHaveLength(1);
  await expect(page.getByLabel('Microphone audio level')).toHaveCount(0);

  // --- Output: speak, pause, resume, stop, replay (cached, no second request).
  const controls = await controlsFor(page, 'B');
  await openVoiceOptions(page);
  await expect(page.getByLabel(/Automatically speak responses/)).not.toBeChecked();
  await closeVoiceOptions(page);
  if (!canPlay(testInfo)) testInfo.annotations.push({ type: 'skipped-playback', description: 'Firefox test host cannot play audio' });
  if (canPlay(testInfo)) {
    await controls.getByRole('button', { name: 'Speak' }).click();
    await expect(controls.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
    expect(calls.synth).toEqual([MSG_B]);
    await page.waitForTimeout(1000);
    const progress = await page.evaluate(() => { const a = (window as unknown as { __audios: HTMLAudioElement[] }).__audios.at(-1); return { t: a?.currentTime ?? 0, paused: a?.paused }; });
    expect(progress.paused).toBe(false);
    expect(progress.t).toBeGreaterThan(0.3);                                 // audio is really playing
    await controls.getByRole('button', { name: 'Pause' }).click();
    await expect(controls.getByRole('button', { name: 'Resume' })).toBeVisible();
    expect(await audible(page)).toBe(0);
    await controls.getByRole('button', { name: 'Resume' }).click();
    await expect(controls.getByRole('button', { name: 'Pause' })).toBeVisible();
    await controls.getByRole('button', { name: 'Stop' }).click();
    await expect(controls.getByRole('button', { name: 'Speak' })).toBeVisible();
    expect(await audible(page)).toBe(0);
    await controls.getByRole('button', { name: 'Speak' }).click();          // replay
    await expect(controls.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
    expect(calls.synth).toEqual([MSG_B]);                                   // served from cache
    await controls.getByRole('button', { name: 'Stop' }).click();

    // Starting the microphone stops playback (no overlapping audio).
    await controls.getByRole('button', { name: 'Speak' }).click();
    await expect(controls.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
    await mic.click();
    await expect(controls.getByRole('button', { name: 'Speak' })).toBeVisible();
    expect(await audible(page)).toBe(0);
    await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  }

  // --- Error handling: a provider failure is shown and playback stays idle.
  await page.reload({ waitUntil: 'domcontentloaded' });                     // clears the audio cache
  calls.synthFail = true;
  const c2 = await controlsFor(page, 'B');
  await c2.getByRole('button', { name: 'Speak' }).click();
  await expect(page.getByText('Speech provider unavailable.')).toBeVisible();
  await expect(c2.getByRole('button', { name: 'Speak' })).toBeVisible();

  // --- Browser fallback: only after explicit visitor consent.
  await openVoiceOptions(page);
  const consent = page.getByLabel(/Allow browser speech services/);
  await expect(consent).not.toBeChecked();
  await expect(page.getByText(/Instant browser recognition/)).toHaveCount(0);
  await consent.check();
  await expect(page.getByText(/Instant browser recognition/).first()).toBeVisible();
  console.log(`[${testInfo.project.name}] transcribe calls=${calls.transcribe.length} synthesize calls=${calls.synth.length}`);
});

test('server speech not configured: honest status, no server playback, browser speech only by consent', async ({ page, request }, testInfo) => {
  // UAT may now have Google TTS configured, so the "not configured" state is forced here; the
  // real config answer is still used for every other field.
  const { calls, realConfig } = await setup(page, request, testInfo, { serverSpeech: false });
  expect(realConfig.server_transcription_available).toBe(true);
  const notes = page.getByRole('note').filter({ hasText: 'Server speech is not available.' });
  await expect(notes).toHaveCount(2);                                          // one per assistant reply
  await expect(notes.first()).toContainText('To listen, allow browser speech services in Voice options.');
  await expect(page.getByLabel('Voice playback controls')).toHaveCount(0);      // no misleading Speak button
  await openVoiceOptions(page);
  await expect(page.getByLabel(/Automatically speak responses/)).not.toBeChecked();   // offered via the consented browser fallback, never auto-enabled
  await expect(page.getByText(/server speech for replies is not available\./)).toBeVisible();
  const consent = page.getByLabel(/Allow browser speech services/);
  await expect(consent).not.toBeChecked();                                      // never auto-enabled
  await expect(page.getByRole('button', { name: 'Speak with browser' })).toHaveCount(0);
  await consent.check();
  await expect(page.getByRole('button', { name: 'Speak with browser' })).toHaveCount(2);
  await expect(notes).toHaveCount(0);
  expect(calls.synth).toHaveLength(0);
  // Voice input still uses the server transcription path.
  await expect(page.getByRole('button', { name: 'Voice input', exact: true })).toBeEnabled();
});

test('pending speech is cancelled and stale audio never plays across replies', async ({ page, request }, testInfo) => {
  const { calls } = await setup(page, request, testInfo, { serverSpeech: true, synthDelayMs: id => (id === MSG_A ? 2500 : 0) });
  const a = await controlsFor(page, 'A');
  const b = await controlsFor(page, 'B');

  // Request A is slow. Stop it while it is still preparing.
  await a.getByRole('button', { name: 'Speak' }).click();
  await expect(a.getByRole('button', { name: 'Preparing audio…' })).toBeVisible();
  await expect(b.getByRole('button', { name: 'Speak' })).toBeDisabled();          // one request at a time
  await a.getByRole('button', { name: 'Stop' }).click();
  await expect(a.getByRole('button', { name: 'Speak' })).toBeEnabled();
  expect(calls.synth).toEqual([MSG_A]);

  if (canPlay(testInfo)) {
    // Play B right away; A's late response must not take over.
    await b.getByRole('button', { name: 'Speak' }).click();
    await expect(b.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
  }
  await page.waitForTimeout(3500);                                                // A's delayed response has arrived
  await expect(a.getByRole('button', { name: 'Speak' })).toBeVisible();           // A never started
  if (canPlay(testInfo)) {
    expect(await audioCount(page)).toBe(1);                                       // only B was ever played
    expect(await audible(page)).toBe(1);
    // Switching to another reply stops the first one: never two voices at once.
    await b.getByRole('button', { name: 'Stop' }).click();
    await a.getByRole('button', { name: 'Speak' }).click();
    await expect(a.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
    await expect(b.getByRole('button', { name: 'Speak' })).toBeVisible();
    expect(await audible(page)).toBe(1);
    // The cancelled A request was never cached, so A is fetched once more; the cache keeps
    // only the most recent reply, so switching replies costs one request each time.
    expect(calls.synth).toEqual([MSG_A, MSG_B, MSG_A]);
  } else {
    expect(await audioCount(page)).toBe(0);
  }
});

for (const scenario of ['conversation switch', 'unmount (tab change)', 'logout'] as const) {
  test(`voice cleanup on ${scenario}`, async ({ page, request }, testInfo) => {
    const playing = canPlay(testInfo);
    // In Chrome audio is actually playing; in Firefox the speech request is still pending.
    const { s, calls } = await setup(page, request, testInfo, { serverSpeech: true, synthDelayMs: () => (playing ? 0 : 2500) });
    const b = await controlsFor(page, 'B');
    await b.getByRole('button', { name: 'Speak' }).click();
    if (playing) {
      await expect(b.getByRole('button', { name: 'Pause' })).toBeVisible({ timeout: 15000 });
      expect(await audible(page)).toBe(1);
    } else {
      await expect(b.getByRole('button', { name: 'Preparing audio…' })).toBeVisible();
    }

    if (scenario === 'conversation switch') {
      await page.getByRole('button', { name: 'New Conversation' }).first().click();
      await expect(page.getByLabel('Voice playback controls')).toHaveCount(0);
    } else if (scenario === 'unmount (tab change)') {
      await page.locator('button', { has: page.locator('svg.lucide-chevron-down') }).first().click();
      await page.getByRole('button', { name: 'Product Showcase' }).click();
      await expect(page.getByLabel('Consultation message input')).toHaveCount(0);
    } else {
      await page.locator('button', { has: page.locator('svg.lucide-chevron-down') }).first().click();
      await page.getByRole('button', { name: 'End Session & Reset Kiosk' }).click();
      await page.getByRole('button', { name: 'Logout Without Report' }).click();
      await expect(page.getByLabel('Consultation message input')).toHaveCount(0);
      expect(await page.evaluate(() => localStorage.getItem('caldim_active_session'))).toBeNull();
    }

    expect(await audible(page)).toBe(0);
    await page.waitForTimeout(3000);                                              // any pending response has arrived
    expect(await audible(page)).toBe(0);                                          // nothing resumed or started late
    if (!playing) expect(await audioCount(page)).toBe(0);
    expect(calls.synth).toEqual([MSG_B]);
    expect(s.conversationId).toBeTruthy();
  });
}
