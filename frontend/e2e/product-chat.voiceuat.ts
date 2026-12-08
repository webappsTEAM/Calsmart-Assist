import { test, expect, type Page, type APIRequestContext } from '@playwright/test';
import { endSessionsAfterEach, startSession, type Session } from './voiceUatHelpers';

// Product-specific chat and automatic speech against the real UAT stack (http://localhost:8090).
// Product chats are created by the real backend: the introduction is deterministic and makes no
// Gemini call. Sending messages is never needed here; any message write is refused so no
// provider quota can be consumed. Browser speech synthesis is replaced by a recorder.
endSessionsAfterEach();

declare global { interface Window { __spoken: string[]; __cancels: number } }

function fakeSpeech() {
  const w = window as unknown as Window & Record<string, unknown>;
  w.__spoken = []; w.__cancels = 0;
  let speaking = false;
  const voice = { voiceURI: 'en-IN-test', name: 'English (India) test', lang: 'en-IN', default: true, localService: true };
  class Utterance { text: string; voice: unknown = null; lang = ''; onend: (() => void) | null = null; onerror: (() => void) | null = null;
    constructor(text: string) { this.text = text; } }
  const synth = {
    get speaking() { return speaking; }, pending: false, paused: false,
    getVoices: () => [voice],
    speak(u: Utterance) { speaking = true; w.__spoken.push(u.text); setTimeout(() => { if (speaking) { speaking = false; u.onend?.(); } }, 1500); },
    cancel() { speaking = false; w.__cancels += 1; },
    pause() {}, resume() {},
    addEventListener() {}, removeEventListener() {},
  };
  Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: synth });
  Object.defineProperty(window, 'SpeechSynthesisUtterance', { configurable: true, value: Utterance });
}

async function open(page: Page, request: APIRequestContext, tab: 'showcase' | 'consultation', speech = false) {
  const s = await startSession(request);
  const writes: string[] = [];
  page.on('request', (r) => {
    const path = new URL(r.url()).pathname;
    if (r.method() !== 'GET' && /messages|queue|regenerate|retry|sessions\/.*\/end|email|report/.test(path)) writes.push(`${r.method()} ${path}`);
  });
  await page.route('**/api/v1/conversations/**/messages/', (route) =>
    route.request().method() === 'GET' ? route.fallback()
      : route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Blocked in UAT test.' }) }));
  // These tests cover the browser-speech path. UAT may have Google TTS configured, so server speech is
  // reported unavailable here and synthesis is refused: no live TTS quota is ever spent by this file.
  await page.route('**/api/v1/voice/config/', async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    await route.fulfill({ response: res, json: { ...body, server_speech_available: false } });
  });
  await page.route('**/api/v1/voice/synthesize/', (route) =>
    route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Blocked in UAT test.' }) }));
  if (speech) await page.addInitScript(fakeSpeech);
  await page.addInitScript(([seed, startTab]) => {
    if (sessionStorage.getItem('__seeded')) return;           // seed once; later reloads keep app state
    sessionStorage.setItem('__seeded', '1');
    localStorage.setItem('caldim_active_visitor', JSON.stringify(seed.visitor));
    localStorage.setItem('caldim_active_session', JSON.stringify(seed.session));
    localStorage.setItem('caldim_active_conversation_id', seed.conversationId);
    localStorage.setItem('caldim_active_tab', startTab);
  }, [s, tab] as [Session, string]);
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  return { s, writes };
}

async function chatFromShowcase(page: Page, product: string) {
  await page.getByRole('button', { name: 'View All Solutions' }).click();
  await page.getByRole('button', { name: `Chat about ${product}`, exact: true }).click();
  await expect(page.getByTestId('product-chat-name')).toHaveText(product, { timeout: 30000 });
}

const intro = (page: Page, product: string) => page.getByText(`This chat covers ${product} only.`, { exact: false });
const activeConversation = (page: Page) => page.evaluate(() => localStorage.getItem('caldim_active_conversation_id'));

test('P-B1 every showcase card has a Chat action that opens a product chat with a grounded introduction', async ({ page, request }) => {
  const { writes } = await open(page, request, 'showcase');
  await page.getByRole('button', { name: 'View All Solutions' }).click();
  const cards = page.getByText('View Architecture & Modules');
  await expect(cards.first()).toBeVisible({ timeout: 15000 });
  const count = await cards.count();
  expect(count).toBeGreaterThan(0);
  await expect(page.getByRole('button', { name: /^Chat about / })).toHaveCount(count);
  // The filters still work and keep the Chat actions.
  await page.getByRole('button', { name: 'Close solutions explorer' }).first().click();

  await chatFromShowcase(page, 'CALBUY');
  const region = page.getByRole('region', { name: 'Product chat' });
  await expect(region).toContainText('Product chat');
  await expect(region).toContainText('Procurement');
  await expect(intro(page, 'CALBUY')).toHaveCount(1);
  await expect(page.getByText('Welcome to the', { exact: false }).first()).toContainText('CALBUY');
  // A consultant-style introduction: plain headings and short paragraphs, no accordions or raw documentation.
  await expect(page.getByRole('heading', { name: 'What is CALBUY?' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'What can you do with it?' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Explore further' })).toBeVisible();
  await expect(page.getByTestId('product-introduction')).toHaveCount(0);
  await expect(page.getByText('Show full documented detail')).toHaveCount(0);
  await expect(page.getByText(/^_?Source:/)).toHaveCount(0);
  // Internal review state stays in the admin console; limitations are stated professionally.
  await expect(page.getByText(/completed documentation review/)).toHaveCount(0);
  await expect(page.getByText(/need confirmation from the CALDIM team/).first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Explain all CALBUY capabilities' })).toBeVisible();
  // The composer keeps attachment, text, language, microphone and send.
  for (const label of ['Attach document or image', 'Consultation message input', 'Send message', 'Voice options']) {
    await expect(page.getByLabel(label, { exact: true }).first()).toBeVisible();
  }
  expect(writes).toEqual([]);   // opening a product chat sends no message, email or report
});

test('P-B2 refresh, back and reopen resume the same product chat without duplicate introductions', async ({ page, request }) => {
  await open(page, request, 'showcase');
  await chatFromShowcase(page, 'CALTIMS');
  const conversation = await activeConversation(page);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.getByTestId('product-chat-name')).toHaveText('CALTIMS', { timeout: 30000 });
  await expect(intro(page, 'CALTIMS')).toHaveCount(1);

  await page.getByRole('button', { name: 'Back to general consultation' }).click();
  await expect(page.getByRole('region', { name: 'Product chat' })).toHaveCount(0);
  expect(await activeConversation(page)).not.toBe(conversation);

  await page.getByRole('button', { name: 'Back to general consultation' }).waitFor({ state: 'detached' });
  await page.evaluate(() => localStorage.setItem('caldim_active_tab', 'showcase'));
  await page.reload({ waitUntil: 'domcontentloaded' });
  await chatFromShowcase(page, 'CALTIMS');
  expect(await activeConversation(page)).toBe(conversation);
  await expect(intro(page, 'CALTIMS')).toHaveCount(1);
});

test('P-B3 a question about another product offers its chat and never switches silently', async ({ page, request }) => {
  await open(page, request, 'showcase');
  await chatFromShowcase(page, 'CALBUY');
  const buy = (await activeConversation(page))!;
  const products = await (await request.get('/api/v1/products/')).json() as { id: string; name: string; slug: string; category: string }[];
  const tims = products.find(p => p.name === 'CALTIMS')!;
  // The deterministic redirect itself is covered by backend test P07; here its message is shown.
  await page.route(`**/api/v1/conversations/${buy}/messages/`, async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    const real = await (await route.fetch()).json() as Record<string, unknown>[];
    const at = new Date().toISOString();
    await route.fulfill({ json: [...real,
      { id: 'c0ffee00-0000-4000-8000-000000000001', role: 'user', content: 'Does CALTIMS track attendance?', created_at: at },
      { id: 'c0ffee00-0000-4000-8000-000000000002', role: 'assistant', created_at: at,
        content: 'This conversation is focused on CALBUY. To explore CALTIMS, please open its dedicated product chat.',
        product_scope: { id: 'x', name: 'CALBUY', slug: 'calbuy', category: '' },
        product_switch: { id: tims.id, name: tims.name, slug: tims.slug, category: tims.category } }] });
  });
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.getByTestId('product-chat-name')).toHaveText('CALBUY', { timeout: 30000 });
  await page.getByRole('button', { name: 'Open CALTIMS chat' }).click();
  await expect(page.getByTestId('product-chat-name')).toHaveText('CALTIMS');
  expect(await activeConversation(page)).not.toBe(buy);
  const detail = await page.evaluate(async (id) => (await fetch(`/api/v1/conversations/${id}/`, {
    headers: { 'X-Session-Token': JSON.parse(localStorage.getItem('caldim_active_session') || '{}').session_token } })).json(), buy);
  expect(detail.product.name).toBe('CALBUY');   // the original conversation keeps its product
});

test('V-B1 automatic speech: offered, consented, speaks a new product introduction once and never replays history', async ({ page, request }) => {
  await open(page, request, 'consultation', true);
  await expect(page.getByLabel('Consultation message input')).toBeVisible({ timeout: 30000 });
  const offer = page.getByRole('region', { name: 'Automatic speech offer' });
  await expect(offer).toBeVisible();
  await expect(offer).toContainText('Automatically speak responses');
  await expect(offer).toContainText(/browser speech service/);   // UAT has no server speech: consent wording shown
  await page.waitForTimeout(800);
  expect(await page.evaluate(() => window.__spoken.length)).toBe(0);   // nothing before consent
  await offer.getByRole('button', { name: 'Turn on' }).click();
  await expect(offer).toHaveCount(0);
  await page.waitForTimeout(800);
  expect(await page.evaluate(() => window.__spoken.length)).toBe(0);   // the greeting is history

  await page.getByRole('button', { name: 'Voice options' }).click();
  await expect(page.getByLabel(/Automatically speak responses/)).toBeChecked();
  await expect(page.getByLabel(/Allow browser speech services/)).toBeChecked();   // given by turning it on
  await page.getByRole('button', { name: 'Close voice options' }).click();

  // Open a new product chat from the showcase: its introduction is spoken exactly once.
  await page.evaluate(() => localStorage.setItem('caldim_active_tab', 'showcase'));
  await page.reload({ waitUntil: 'domcontentloaded' });
  await chatFromShowcase(page, 'CAL Asset Management');
  await expect.poll(() => page.evaluate(() => window.__spoken.length)).toBe(1);
  const spoken = await page.evaluate(() => window.__spoken[0]);
  expect(spoken).toContain('Welcome to the CAL Asset Management product chat');
  expect(spoken).not.toContain('**');
  await page.waitForTimeout(2500);
  expect(await page.evaluate(() => window.__spoken.length)).toBe(1);   // polling never repeats it

  // Closing the product chat stops speech; a refresh keeps the setting but replays nothing.
  const cancelsBefore = await page.evaluate(() => window.__cancels);
  await page.getByRole('button', { name: 'Close product chat' }).click();
  expect(await page.evaluate(() => window.__cancels)).toBeGreaterThan(cancelsBefore);
  await page.evaluate(() => localStorage.setItem('caldim_active_tab', 'consultation'));
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.getByTestId('product-chat-name')).toHaveText('CAL Asset Management', { timeout: 30000 });
  await page.waitForTimeout(2000);
  expect(await page.evaluate(() => window.__spoken.length)).toBe(0);
  await page.getByRole('button', { name: 'Voice options' }).click();
  await expect(page.getByLabel(/Automatically speak responses/)).toBeChecked();
  // Withdrawing consent turns automatic speech off.
  await page.getByLabel(/Allow browser speech services/).uncheck();
  await expect(page.getByLabel(/Automatically speak responses/)).not.toBeChecked();
});

test('V-B2 Not now declines without enabling anything', async ({ page, request }) => {
  await open(page, request, 'consultation', true);
  const offer = page.getByRole('region', { name: 'Automatic speech offer' });
  await offer.getByRole('button', { name: 'Not now' }).click();
  await expect(offer).toHaveCount(0);
  await page.getByRole('button', { name: 'Voice options' }).click();
  await expect(page.getByLabel(/Automatically speak responses/)).not.toBeChecked();
  await expect(page.getByLabel(/Allow browser speech services/)).not.toBeChecked();
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.getByLabel('Consultation message input')).toBeVisible({ timeout: 30000 });
  await expect(page.getByRole('region', { name: 'Automatic speech offer' })).toHaveCount(0);   // asked once per session
});

test('P-B4 @responsive product chat header and showcase Chat action fit a phone screen', async ({ page, request }) => {
  await open(page, request, 'showcase');
  await page.getByRole('button', { name: 'View All Solutions' }).click();
  const chat = page.getByRole('button', { name: 'Chat about CALBUY', exact: true });
  await chat.scrollIntoViewIfNeeded();
  const box = await chat.boundingBox();
  const width = page.viewportSize()!.width;
  expect(box && box.x >= 0 && box.x + box.width <= width).toBeTruthy();
  await chat.click();
  await expect(page.getByTestId('product-chat-name')).toHaveText('CALBUY', { timeout: 30000 });
  for (const name of ['Back to general consultation', 'Close product chat']) {
    const b = await page.getByRole('button', { name }).boundingBox();
    expect(b && b.x >= 0 && b.x + b.width <= width && b.height >= 32).toBeTruthy();
  }
});
