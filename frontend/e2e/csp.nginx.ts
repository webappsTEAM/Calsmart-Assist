import { test, expect, type Page, type APIRequestContext } from '@playwright/test';

// B2 — Content Security Policy on the nginx-served production build with a real backend.
// CSP_PHASE=report-only checks the Report-Only header and records violations instead of failing on them.
const REPORT_ONLY = process.env.CSP_PHASE === 'report-only';

type Violation = { directive: string; blocked: string; sample: string; disposition: string };

async function trackViolations(page: Page) {
  await page.addInitScript(() => {
    (window as any).__csp = [];
    document.addEventListener('securitypolicyviolation', (e) => {
      (window as any).__csp.push({ directive: e.effectiveDirective, blocked: e.blockedURI, sample: e.sample, disposition: e.disposition });
    });
  });
}

async function violations(page: Page): Promise<Violation[]> {
  return page.evaluate(() => (window as any).__csp || []);
}

async function expectNoUnexplainedViolations(page: Page, testInfo: any) {
  const found = await violations(page);
  if (found.length) testInfo.annotations.push({ type: 'csp-violations', description: JSON.stringify(found) });
  console.log(`[${testInfo.project.name}] ${testInfo.title}: violations=${JSON.stringify(found)}`);
  if (!REPORT_ONLY) expect(found).toEqual([]);
}

async function startSession(request: APIRequestContext) {
  const res = await request.post('/api/v1/sessions/anonymous/', { data: {} });
  expect(res.ok(), await res.text()).toBeTruthy();
  const body = await res.json();
  return { visitor: body.visitor, session: body.session, conversationId: body.conversation_id as string, token: body.session.session_token as string };
}

async function openConsultation(page: Page, s: Awaited<ReturnType<typeof startSession>>) {
  await page.addInitScript((s) => {
    localStorage.setItem('caldim_active_visitor', JSON.stringify(s.visitor));
    localStorage.setItem('caldim_active_session', JSON.stringify(s.session));
    localStorage.setItem('caldim_active_conversation_id', s.conversationId);
    localStorage.setItem('caldim_active_tab', 'consultation');
  }, s);
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await expect(page.getByLabel('Consultation message input')).toBeVisible({ timeout: 30000 });
}

test.beforeEach(async ({ page }) => { await trackViolations(page); });

test('B2-T01 nginx serves the enforced CSP header on the SPA', async ({ request }) => {
  const res = await request.get('/');
  const headers = res.headers();
  const policy = REPORT_ONLY ? headers['content-security-policy-report-only'] : headers['content-security-policy'];
  expect(policy, JSON.stringify(headers)).toBeTruthy();
  if (!REPORT_ONLY) expect(headers['content-security-policy-report-only']).toBeUndefined();
  for (const directive of ["default-src 'self'", "script-src 'self'", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'", "form-action 'self'"]) {
    expect(policy).toContain(directive);
  }
  expect(policy).not.toContain('unsafe-eval');
  expect(policy).not.toMatch(/script-src[^;]*unsafe-inline/);
  expect(headers['x-frame-options']).toBe('DENY');
});

test('B2-T02/T03/T06 app loads and a real chat turn round-trips under the policy', async ({ page, request }, testInfo) => {
  const s = await startSession(request);
  await openConsultation(page, s);
  const question = `CSP check ${Date.now()}: how should we track machine downtime?`;
  await page.getByLabel('Consultation message input').fill(question);
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByText(question)).toBeVisible();
  // Wait for the queued turn to be answered by the real worker, then for the UI to show it.
  let reply = '';
  await expect.poll(async () => {
    const res = await request.get(`/api/v1/conversations/${s.conversationId}/messages/`, { headers: { 'X-Session-Token': s.token } });
    const msgs = await res.json();
    const last = msgs.filter((m: any) => m.role === 'assistant').pop();
    reply = last && msgs.findIndex((m: any) => m.content === question) < msgs.indexOf(last) ? last.content : '';
    return reply.length > 0;
  }, { timeout: 90000, intervals: [1000] }).toBeTruthy();
  const snippet = reply.replace(/[#*_`>|-]/g, ' ').split(/\s+/).filter((w) => w.length > 5).slice(0, 3).join(' ');
  await expect(page.locator('main, #root').getByText(snippet.split(' ')[0], { exact: false }).first()).toBeVisible({ timeout: 30000 });
  await expectNoUnexplainedViolations(page, testInfo);
});

const MOCK_REPLY = [
  '## Downtime tracking plan',
  '',
  '| Step | Owner |',
  '|---|---|',
  '| Log stoppage reasons | Shift lead |',
  '',
  'Raw HTML must stay inert: <img src="x" onerror="window.__xss=1"> <script>window.__xss=2</script>',
  '',
  '```mermaid',
  'flowchart LR',
  '  A[Receive downtime event] --> B[Classify reason] --> C[Review weekly]',
  '```',
].join('\n');

test('B2-T04/T05/T06 charts, Mermaid diagrams and sanitized Markdown render', async ({ page, request }, testInfo) => {
  const s = await startSession(request);
  await page.route(`**/api/v1/conversations/${s.conversationId}/messages/`, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      { id: 'a1b2c3d4-0000-4000-8000-000000000001', role: 'user', content: 'Show me a plan', created_at: new Date().toISOString() },
      { id: 'a1b2c3d4-0000-4000-8000-000000000002', role: 'assistant', content: MOCK_REPLY, created_at: new Date().toISOString(),
        chart: { title: 'Monthly downtime hours', chart_type: 'bar', unit: 'hours',
                 data: [{ label: 'Jan', value: 12 }, { label: 'Feb', value: 9 }, { label: 'Mar', value: 6 }] } },
    ]) });
  });
  await openConsultation(page, s);
  await expect(page.locator('table').filter({ hasText: 'Log stoppage reasons' })).toBeVisible({ timeout: 30000 });
  await expect(page.locator('svg').filter({ hasText: 'Receive downtime event' }).first()).toBeVisible({ timeout: 30000 });
  await expect(page.locator('.recharts-surface').first()).toBeVisible();
  expect(await page.locator('.recharts-bar-rectangle').count()).toBeGreaterThan(0);
  expect(await page.evaluate(() => (window as any).__xss)).toBeUndefined();
  await expectNoUnexplainedViolations(page, testInfo);
});

test('B2-T07/T08 inline and external scripts are blocked', async ({ page, request }) => {
  test.skip(REPORT_ONLY, 'Blocking is only asserted under the enforced policy');
  const s = await startSession(request);
  await page.route('https://scripts.example.test/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/javascript', body: 'window.__external = 1;' }));
  await openConsultation(page, s);
  const result = await page.evaluate(async () => {
    const inline = document.createElement('script');
    inline.textContent = 'window.__inline = 1;';
    document.body.appendChild(inline);
    const handlerHost = document.createElement('div');
    handlerHost.innerHTML = '<img src="data:," onerror="window.__handler = 1">';
    document.body.appendChild(handlerHost);
    const external = document.createElement('script');
    external.src = 'https://scripts.example.test/payload.js';
    const loaded = await new Promise((resolve) => { external.onload = () => resolve('loaded'); external.onerror = () => resolve('blocked'); document.body.appendChild(external); });
    await new Promise((r) => setTimeout(r, 500));
    return { inline: (window as any).__inline, handler: (window as any).__handler, external: (window as any).__external, loaded };
  });
  expect(result).toEqual({ inline: undefined, handler: undefined, external: undefined, loaded: 'blocked' });
  const directives = (await violations(page)).map((v) => v.directive);
  expect(directives).toEqual(expect.arrayContaining(['script-src-elem']));
});

test('B2-T09 the app cannot be framed by another origin', async ({ page, baseURL }, testInfo) => {
  test.skip(REPORT_ONLY, 'frame-ancestors is not report-only enforceable');
  // Bounded probe: a frame blocked by frame-ancestors may never answer (Firefox
  // shows an error document), so a probe that times out counts as "not mounted".
  const probe = async (frame: import('@playwright/test').Frame | undefined) => {
    if (!frame) return { url: 'none', mounted: false };
    const mounted = await Promise.race([
      frame.evaluate(() => {
        const root = document.getElementById('root');
        return Boolean(root && root.childElementCount > 0);
      }).catch(() => false),
      new Promise<boolean>((resolve) => setTimeout(() => resolve(false), 8000)),
    ]);
    return { url: frame.url(), mounted };
  };
  // Control: the probe does detect a mounted #root inside an iframe.
  await page.setContent('<iframe id="control" srcdoc="<div id=root><p>mounted</p></div>"></iframe>');
  await page.waitForTimeout(1000);
  const control = await probe(page.frames().find((f) => f !== page.mainFrame()));
  expect(control.mounted).toBe(true);

  await page.setContent(`<iframe id="victim" src="${baseURL}/" width="800" height="600"></iframe>`);
  await page.waitForTimeout(4000);
  const victim = await probe(page.frames().find((f) => f !== page.mainFrame()));
  console.log(`[${testInfo.project.name}] B2-T09 framed app: url=${victim.url} mounted=${victim.mounted}`);
  expect(victim.mounted).toBe(false);
});

test('B2-T10 blob audio playback works', async ({ page, request }, testInfo) => {
  const s = await startSession(request);
  await openConsultation(page, s);
  const outcome = await page.evaluate(async () => {
    const rate = 8000, samples = 1600;
    const buf = new ArrayBuffer(44 + samples * 2);
    const v = new DataView(buf);
    const w = (o: number, str: string) => [...str].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
    w(0, 'RIFF'); v.setUint32(4, 36 + samples * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
    v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, samples * 2, true);
    const url = URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }));
    const audio = new Audio();
    const result = await new Promise<string>((resolve) => {
      audio.onloadedmetadata = () => resolve(`ok:${audio.duration.toFixed(2)}`);
      audio.onerror = () => resolve('error');
      setTimeout(() => resolve('timeout'), 10000);
      audio.src = url;
      audio.load();
    });
    URL.revokeObjectURL(url);
    return result;
  });
  expect(outcome).toBe('ok:0.20');
  await expectNoUnexplainedViolations(page, testInfo);
});

const PNG_1x1 = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');

test('B2-T11 document upload, authenticated preview and download work', async ({ page, request }, testInfo) => {
  const s = await startSession(request);
  const created = await request.post('/api/v1/uploads/sessions/create/', { data: { conversation_id: s.conversationId }, headers: { 'X-Session-Token': s.token } });
  expect(created.ok(), await created.text()).toBeTruthy();
  const { session_id, raw_token } = await created.json();
  const uploaded = await request.post(`/api/v1/uploads/sessions/${session_id}/upload/`, {
    headers: { 'X-Upload-Token': raw_token },
    multipart: { token: raw_token,
      files: { name: 'plant-notes.txt', mimeType: 'text/plain', buffer: Buffer.from('Line 3 downtime notes') } },
  });
  expect(uploaded.status(), await uploaded.text()).toBe(201);
  const textDoc = (await uploaded.json()).documents[0];
  const image = await request.post(`/api/v1/uploads/sessions/${session_id}/upload/`, {
    headers: { 'X-Upload-Token': raw_token },
    multipart: { token: raw_token, files: { name: 'pixel.png', mimeType: 'image/png', buffer: PNG_1x1 } },
  });
  expect(image.status(), await image.text()).toBe(201);
  const imageDoc = (await image.json()).documents[0];
  await openConsultation(page, s);
  const preview = await page.evaluate(async ({ url, token }) => {
    const res = await fetch(url, { headers: { 'X-Session-Token': token } });
    const objectUrl = URL.createObjectURL(await res.blob());
    const img = new Image();
    const ok = await new Promise((resolve) => { img.onload = () => resolve(img.naturalWidth); img.onerror = () => resolve(0); img.src = objectUrl; });
    return ok;
  }, { url: imageDoc.download_url, token: s.token });
  expect(preview).toBe(1);
  const downloadPromise = page.waitForEvent('download');
  await page.evaluate(async ({ url, token }) => {
    const res = await fetch(url, { headers: { 'X-Session-Token': token } });
    const objectUrl = URL.createObjectURL(await res.blob());
    const a = document.createElement('a');
    a.href = objectUrl; a.download = 'plant-notes.txt';
    document.body.appendChild(a); a.click(); a.remove();
  }, { url: textDoc.download_url, token: s.token });
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe('plant-notes.txt');
  await expectNoUnexplainedViolations(page, testInfo);
});

function minimalPdf(text: string): Buffer {
  const objs = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    '', // content stream (filled below)
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ];
  const stream = `BT /F1 18 Tf 20 70 Td (${text}) Tj ET`;
  objs[3] = `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  let out = '%PDF-1.4\n';
  const offsets: number[] = [];
  objs.forEach((o, i) => { offsets.push(out.length); out += `${i + 1} 0 obj\n${o}\nendobj\n`; });
  const xref = out.length;
  out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n` + offsets.map((o) => `${String(o).padStart(10, '0')} 00000 n \n`).join('');
  out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, 'latin1');
}

test('B2-T11 PDF preview renders through the app preview modal (pdf.js worker)', async ({ page, request }, testInfo) => {
  const s = await startSession(request);
  const created = await request.post('/api/v1/uploads/sessions/create/', { data: { conversation_id: s.conversationId }, headers: { 'X-Session-Token': s.token } });
  const { session_id, raw_token } = await created.json();
  const uploaded = await request.post(`/api/v1/uploads/sessions/${session_id}/upload/`, {
    headers: { 'X-Upload-Token': raw_token },
    multipart: { token: raw_token, files: { name: 'line-3-report.pdf', mimeType: 'application/pdf', buffer: minimalPdf('Line 3 downtime') } },
  });
  expect(uploaded.status(), await uploaded.text()).toBe(201);
  const doc = (await uploaded.json()).documents[0];
  await page.route(`**/api/v1/conversations/${s.conversationId}/messages/`, async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      { id: 'b1b2c3d4-0000-4000-8000-000000000001', role: 'user', content: 'Please review the attached report', created_at: new Date().toISOString(),
        user_attachments: [doc] },
    ]) });
  });
  await openConsultation(page, s);
  await page.getByRole('button', { name: /line-3-report\.pdf/ }).first().click();
  const canvas = page.locator('canvas').first();
  await expect(canvas).toBeVisible({ timeout: 30000 });
  await expect.poll(async () => canvas.evaluate((c: HTMLCanvasElement) => c.width), { timeout: 30000 }).toBeGreaterThan(0);
  await expectNoUnexplainedViolations(page, testInfo);
});
