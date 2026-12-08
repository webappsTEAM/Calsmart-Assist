import { readFileSync } from 'node:fs';
import { test, expect, type Page, type APIRequestContext, type TestInfo } from '@playwright/test';

// Shared setup for the local voice UAT specs (*.voiceuat.ts). Real nginx build, real backend
// (VOICE_ENABLED=true, PostgreSQL, Redis) and real visitor sessions; the provider-backed
// endpoints (transcribe, synthesize) are MOCKED, so no Groq or Google request is made.
export const MP3 = readFileSync(new URL('./fixtures/tone-4s.mp3', import.meta.url)).toString('base64');
export const MSG_A = 'b1b2c3d4-0000-4000-8000-000000000002';
export const MSG_B = 'b1b2c3d4-0000-4000-8000-000000000004';

export type Session = { visitor: unknown; session: { id: string }; conversationId: string; token: string };
const sessions: Session[] = [];

export async function startSession(request: APIRequestContext): Promise<Session> {
  const res = await request.post('/api/v1/sessions/anonymous/', { data: {} });
  expect(res.ok(), await res.text()).toBeTruthy();
  const body = await res.json();
  const s = { visitor: body.visitor, session: body.session, conversationId: body.conversation_id as string, token: body.session.session_token as string };
  sessions.push(s);
  return s;
}

/** End every session a test opened (no report), keeping runs under the per-IP session cap. */
export function endSessionsAfterEach() {
  test.afterEach(async ({ request }) => {
    for (const s of sessions.splice(0)) {
      await request.post(`/api/v1/sessions/${s.session.id}/end/`, {
        headers: { 'X-Session-Token': s.token }, data: { send_report_email: false, closure_reason: 'visitor_logout' },
      }).catch(() => undefined);
    }
  });
}

export const canPlay = (testInfo: TestInfo) => testInfo.project.name !== 'firefox-desktop';

export type TranscribeCall = { conversation: string; bytes: number; language: string; segment: string; recording: string };
export type Options = {
  serverSpeech?: boolean;
  config?: Record<string, unknown>;
  synthDelayMs?: (messageId: string) => number;
  transcribe?: (call: TranscribeCall, index: number) => { status?: number; body: Record<string, unknown>; delayMs?: number };
  messages?: { id: string; role: string; content: string }[];
  initScript?: () => void;
};

const field = (body: string, name: string) => body.match(new RegExp(`name="${name}"\\r\\n\\r\\n([^\\r]*)`))?.[1] ?? '';

/** Opens the consultation with persisted replies and mocked providers; records every call. */
export async function setup(page: Page, request: APIRequestContext, testInfo: TestInfo, opts: Options = {}) {
  if (testInfo.project.name !== 'firefox-desktop') await page.context().grantPermissions(['microphone']);
  const s = await startSession(request);
  const cfg = await request.get('/api/v1/voice/config/', { headers: { 'X-Session-Token': s.token } });
  const realConfig = await cfg.json();
  expect(realConfig).toMatchObject({ enabled: true });

  const calls = { transcribe: [] as TranscribeCall[], synth: [] as string[], synthFail: false, other: [] as string[] };
  if (opts.serverSpeech !== undefined || opts.config) {
    // Keep the real backend answer and override only what the test needs.
    await page.route('**/api/v1/voice/config/', async (route) => {
      const res = await route.fetch();
      const real = await res.json();
      await route.fulfill({ response: res, json: { ...real, ...opts.config, ...(opts.serverSpeech !== undefined ? { server_speech_available: opts.serverSpeech } : {}) } });
    });
  }
  await page.route('**/api/v1/voice/transcribe/', async (route) => {
    const raw = route.request().postDataBuffer() ?? Buffer.alloc(0);
    const text = raw.toString('latin1');
    const call = { conversation: field(text, 'conversation_id'), bytes: raw.length, language: field(text, 'language'),
      segment: field(text, 'segment_index'), recording: field(text, 'recording_id') };
    calls.transcribe.push(call);
    const reply = opts.transcribe?.(call, calls.transcribe.length - 1) ?? { body: { transcript: 'synthetic speech', language: 'en', duration_ms: 900 } };
    if (reply.delayMs) await new Promise(r => setTimeout(r, reply.delayMs));
    await route.fulfill({ status: reply.status ?? 200, contentType: 'application/json', body: JSON.stringify(reply.body) }).catch(() => undefined);
  });
  await page.route('**/api/v1/voice/synthesize/', async (route) => {
    const messageId = JSON.parse(route.request().postData() || '{}').message_id as string;
    calls.synth.push(messageId);
    const delay = opts.synthDelayMs?.(messageId) ?? 0;
    if (delay) await new Promise(r => setTimeout(r, delay));
    const response = calls.synthFail
      ? { status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Speech provider unavailable.' }) }
      : { status: 200, contentType: 'application/json', body: JSON.stringify({ audio_chunks: [MP3, MP3] }) };
    await route.fulfill(response).catch(() => undefined);   // the page may have aborted it
  });
  // Writes to the consultation are recorded; anything that could start a Gemini turn is refused.
  await page.route('**/api/v1/conversations/**', async (route) => {
    const method = route.request().method();
    if (method === 'GET') return route.fallback();
    const path = new URL(route.request().url()).pathname;
    calls.other.push(`${method} ${path}`);
    if (/messages|queue|regenerate|chat|retry/.test(path)) {
      return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Blocked in voice UAT tests.' }) });
    }
    return route.fallback();
  });
  const at = new Date().toISOString();
  const messages = opts.messages ?? [
    { id: 'b1b2c3d4-0000-4000-8000-000000000001', role: 'user', content: 'How do I track downtime?' },
    { id: MSG_A, role: 'assistant', content: 'Here is a short answer about downtime tracking.' },
    { id: 'b1b2c3d4-0000-4000-8000-000000000003', role: 'user', content: 'And energy use?' },
    { id: MSG_B, role: 'assistant', content: 'Energy use is reported per machine and shift.' },
  ];
  await page.route(`**/api/v1/conversations/${s.conversationId}/messages/`, async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(messages.map(m => ({ ...m, created_at: at }))) });
  });
  // Record every media element asked to play and every microphone track handed out.
  await page.addInitScript(() => {
    const w = window as unknown as { __audios: HTMLMediaElement[]; __tracks: MediaStreamTrack[] };
    w.__audios = []; w.__tracks = [];
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) {
      if (!w.__audios.includes(this)) w.__audios.push(this);
      return play.call(this);
    };
    const gum = navigator.mediaDevices?.getUserMedia?.bind(navigator.mediaDevices);
    if (gum) navigator.mediaDevices.getUserMedia = async (c) => { const stream = await gum(c); w.__tracks.push(...stream.getTracks()); return stream; };
  });
  if (opts.initScript) await page.addInitScript(opts.initScript);
  await page.addInitScript((s) => {
    localStorage.setItem('caldim_active_visitor', JSON.stringify(s.visitor));
    localStorage.setItem('caldim_active_session', JSON.stringify(s.session));
    localStorage.setItem('caldim_active_conversation_id', s.conversationId);
    localStorage.setItem('caldim_active_tab', 'consultation');
  }, s);
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await expect(page.getByLabel('Consultation message input')).toBeVisible({ timeout: 30000 });
  return { s, calls, realConfig };
}

export const audible = (page: Page) => page.evaluate(() =>
  (window as unknown as { __audios: HTMLMediaElement[] }).__audios.filter(a => !a.paused).length);
export const audioCount = (page: Page) => page.evaluate(() => (window as unknown as { __audios: HTMLMediaElement[] }).__audios.length);
export const liveTracks = (page: Page) => page.evaluate(() =>
  (window as unknown as { __tracks: MediaStreamTrack[] }).__tracks.filter(t => t.readyState === 'live').length);
export const controlsFor = async (page: Page, which: 'A' | 'B') => {
  const all = page.getByLabel('Voice playback controls');
  await expect(all).toHaveCount(2);
  return all.nth(which === 'A' ? 0 : 1);
};
export async function openVoiceOptions(page: Page) {
  const panel = page.getByRole('dialog', { name: 'Voice options panel' });
  if (!(await panel.isVisible())) await page.getByRole('button', { name: 'Voice options' }).click();
  await expect(panel).toBeVisible();
  return panel;
}
export async function closeVoiceOptions(page: Page) {
  const panel = page.getByRole('dialog', { name: 'Voice options panel' });
  if (await panel.isVisible()) await page.getByRole('button', { name: 'Close voice options' }).click();
}
