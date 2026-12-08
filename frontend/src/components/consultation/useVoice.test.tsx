// @vitest-environment jsdom
import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { planTranscription, useVoice } from './useVoice';

type Json = Record<string, unknown>;
type Reply = { status?: number; body: Json } | Promise<{ status?: number; body: Json }>;

// --- Draft harness: plays the role of the chat input.
function makeDraft(initial = '') {
  const draft = { value: initial, get: () => draft.value, set: (v: string) => { draft.value = v; } };
  return draft;
}

// --- Network: config plus scripted transcription replies; every request is recorded.
const calls: { path: string; form?: FormData }[] = [];
let config: Json;
let replies: Reply[];
let vocabulary: Json;
function installFetch() {
  vi.stubGlobal('fetch', vi.fn().mockImplementation(async (path: string, init?: RequestInit) => {
    calls.push({ path, form: init?.body instanceof FormData ? init.body : undefined });
    if (init?.signal?.aborted) throw Object.assign(new Error('aborted'), { name: 'AbortError' });
    if (path.endsWith('config/')) return { ok: true, status: 200, json: async () => config };
    if (path.includes('vocabulary/')) return { ok: true, status: 200, json: async () => vocabulary };
    const reply = await (replies.shift() ?? { body: { transcript: 'spoken words' } });
    const status = reply.status ?? 200;
    return { ok: status < 300, status, json: async () => reply.body };
  }));
}
const transcribeCalls = () => calls.filter(c => c.path.endsWith('transcribe/'));
const deferred = () => { let resolve!: (r: { status?: number; body: Json }) => void; const promise = new Promise<{ status?: number; body: Json }>(r => { resolve = r; }); return { promise, resolve }; };

// --- Microphone: tracks plus a fake ScriptProcessor we drive frame by frame.
const stopTrack = vi.fn();
let processor: { onaudioprocess: ((e: unknown) => void) | null } | null;
class PcmContext {
  sampleRate = 16000;
  destination = {};
  createScriptProcessor() { processor = { onaudioprocess: null, connect() {}, disconnect() {} } as never; return processor; }
  createGain() { return { gain: { value: 1 }, connect() {} }; }
  createMediaStreamSource() { return { connect() {} }; }
  close() { return Promise.resolve(); }
}
class AnalyserOnlyContext {
  createAnalyser() { return { fftSize: 32, getByteTimeDomainData: () => {} }; }
  createMediaStreamSource() { return { connect: () => {} }; }
  close() { return Promise.resolve(); }
}
const FRAME = 1600; // 100 ms at 16 kHz
function feed(amp: number, frames: number) {
  for (let i = 0; i < frames; i++) {
    const data = new Float32Array(FRAME).fill(amp);
    act(() => { processor?.onaudioprocess?.({ inputBuffer: { getChannelData: () => data } }); });
  }
}
class Recorder {
  static current: Recorder;
  state: 'inactive' | 'recording' = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  constructor() { Recorder.current = this; }
  start() { this.state = 'recording'; }
  stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob(['audio']) }); this.onstop?.(); }
}

const fastConfig = {
  enabled: true, browser_fallback_enabled: true, max_seconds: 30, live_transcription: true, server_transcription_available: true,
  languages: ['auto', 'en', 'ta', 'hi', 'te', 'kn', 'ml'],
  vad: { initial_silence_ms: 1000, end_silence_ms: 800, pause_ms: 300, min_rms: 0.012, onset_ms: 150 },
  segment: { min_seconds: 0.5, max_seconds: 2, overlap_ms: 200 },
  stt_quota: { seconds_remaining: 300, requests_remaining: 100, minute_requests_remaining: 18, min_seconds_per_request: 10 },
};

beforeEach(() => {
  sessionStorage.clear();
  vi.clearAllMocks();
  calls.length = 0; replies = []; processor = null;
  config = { ...fastConfig };
  vocabulary = { corrections: [], phrases: [] };
  Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true });
  Object.defineProperty(window, 'MediaRecorder', { value: Recorder, configurable: true });
  Object.defineProperty(window, 'AudioContext', { configurable: true, value: PcmContext });
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: {
    getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] }),
  } });
  installFetch();
});
afterEach(() => { vi.unstubAllGlobals(); delete (window as unknown as Json).SpeechRecognition; });

async function ready(draft = makeDraft(), conversation = 'conversation') {
  const hook = renderHook(({ c }) => useVoice('token', c, draft), { initialProps: { c: conversation } });
  await waitFor(() => expect(hook.result.current.enabled).toBe(true));
  return { ...hook, draft };
}

describe('live dictation (PCM capture, mocked Groq)', () => {
  it('V01 listens immediately after permission and V02 shows words before recording stops', async () => {
    const { result, draft } = await ready(makeDraft('Note:'));
    replies.push({ body: { transcript: 'the pump trips', language: 'en' } });
    await act(async () => { await result.current.start(); });
    expect(result.current.state).toBe('recording');
    expect(result.current.mode).toBe('live');
    feed(0.1, 6); feed(0, 4);                                 // speech, then a natural pause
    await waitFor(() => expect(draft.value).toBe('Note: the pump trips'));
    expect(result.current.state).toBe('recording');           // still listening
    const form = transcribeCalls()[0].form!;
    expect(form.get('language')).toBe('auto');                // V04 no English hard-coding
    expect(form.get('segment_index')).toBe('0');
    expect((form.get('audio') as File).type).toBe('audio/wav');
  });

  it('V03 the final transcript stays editable and the next recording appends without duplication', async () => {
    const { result, draft } = await ready();
    replies.push({ body: { transcript: 'first part' } }, { body: { transcript: 'second part' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('first part');
    draft.value = 'first part, edited';
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('first part, edited second part');
  });

  it('V05 shows the provider-detected language and never invents one', async () => {
    const { result } = await ready();
    replies.push({ body: { transcript: 'வணக்கம்', language: 'ta' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.detectedLanguage).toBe('ta'));
    replies.push({ body: { transcript: 'hello', language: null } });
    await act(async () => { await result.current.start(); });
    expect(result.current.detectedLanguage).toBe('');
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(result.current.detectedLanguage).toBe('');
  });

  it('V07/V08 a thinking pause continues; sustained silence stops and sends the rest', async () => {
    config = { ...fastConfig, segment: { min_seconds: 10, max_seconds: 20, overlap_ms: 200 } };
    const { result, draft } = await ready();
    replies.push({ body: { transcript: 'whole utterance' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 5); feed(0, 6); feed(0.1, 5);
    expect(result.current.state).toBe('recording');
    expect(transcribeCalls()).toHaveLength(0);
    feed(0, 9);
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('whole utterance');
    expect(transcribeCalls()).toHaveLength(1);
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it('V09 silence-only input sends nothing and explains why', async () => {
    const { result, draft } = await ready(makeDraft('typed'));
    await act(async () => { await result.current.start(); });
    feed(0, 11);
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(transcribeCalls()).toHaveLength(0);
    expect(result.current.error).toBe('No speech detected. Nothing was sent.');
    expect(draft.value).toBe('typed');
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it('V10 segments stay in spoken order even when the first reply is slow', async () => {
    const { result, draft } = await ready();
    const slow = deferred();
    replies.push(slow.promise, { body: { transcript: 'second.' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4); feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(transcribeCalls()).toHaveLength(1));
    await act(async () => { await new Promise(r => setTimeout(r, 20)); });
    expect(transcribeCalls()).toHaveLength(1);                // one request at a time
    await act(async () => { slow.resolve({ body: { transcript: 'First.' } }); });
    await waitFor(() => expect(draft.value).toBe('First. second.'));
    expect(transcribeCalls().map(c => c.form!.get('segment_index'))).toEqual(['0', '1']);
  });

  it('V11 overlapping audio at a forced cut does not duplicate words', async () => {
    const { result, draft } = await ready();
    replies.push({ body: { transcript: 'the motor runs hot' } }, { body: { transcript: 'runs hot under load' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 21);
    await waitFor(() => expect(draft.value).toBe('the motor runs hot'));
    feed(0.1, 3); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('the motor runs hot under load');
  });

  it('V12 typed text is preserved and edits during dictation are not overwritten', async () => {
    const { result, draft } = await ready(makeDraft('Existing'));
    replies.push({ body: { transcript: 'hello' } }, { body: { transcript: 'world' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(draft.value).toBe('Existing hello'));
    draft.value = 'Existing hello, edited';
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('Existing hello, edited world');
  });

  it('V13 Cancel restores the draft from before the recording and aborts pending work', async () => {
    const { result, draft } = await ready(makeDraft('Draft'));
    const slow = deferred();
    replies.push({ body: { transcript: 'spoken' } }, slow.promise);
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(draft.value).toBe('Draft spoken'));
    feed(0.1, 6); feed(0, 4);
    act(() => result.current.discard());
    await act(async () => { slow.resolve({ body: { transcript: 'late' } }); });
    expect(draft.value).toBe('Draft');
    expect(result.current.state).toBe('idle');
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it('V14 a conversation switch discards a late transcription', async () => {
    const { result, draft, rerender } = await ready(makeDraft(''), 'a');
    const slow = deferred();
    replies.push(slow.promise);
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4);
    rerender({ c: 'b' });
    await act(async () => { slow.resolve({ body: { transcript: 'stale words' } }); });
    expect(draft.value).toBe('');
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it('V15 unmount releases the microphone', async () => {
    const { result, unmount } = await ready();
    await act(async () => { await result.current.start(); });
    feed(0.1, 3);
    unmount();
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it('V16 a quota refusal stops dictation, keeps recognised words and sends nothing more', async () => {
    const { result, draft } = await ready();
    replies.push({ body: { transcript: 'kept words' } }, { status: 429, body: { error: 'limit', quota_exhausted: true,
      stt_quota: { seconds_remaining: 0, requests_remaining: 0, minute_requests_remaining: 0, min_seconds_per_request: 10 } } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4); feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('kept words');
    expect(result.current.error).toMatch(/limit reached/);
    expect(stopTrack).toHaveBeenCalledTimes(1);
    await act(async () => { await result.current.start(); });   // exhausted: no microphone, no request
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
    expect(transcribeCalls()).toHaveLength(2);
  });

  it('a failed live segment pauses live mode and the rest is transcribed once at the end', async () => {
    const { result, draft } = await ready();
    replies.push({ body: { transcript: 'one' } }, { status: 504, body: { error: 'Speech provider timed out.' } }, { body: { transcript: 'two three' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4); feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(result.current.notice).toMatch(/paused/));
    feed(0.1, 6); feed(0, 4);                                  // not sent individually
    expect(transcribeCalls()).toHaveLength(2);
    act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(transcribeCalls()).toHaveLength(3);
    expect(draft.value).toBe('one two three');
  });

  it('an expired session stops dictation with a clear message', async () => {
    const { result } = await ready();
    replies.push({ status: 401, body: { error: 'Active session required.' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4);
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(result.current.error).toMatch(/session has expired/);
  });

  it('V21 dictation only talks to the voice endpoints (no consultation or Gemini call)', async () => {
    const { result } = await ready();
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); feed(0, 4); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(calls.every(c => c.path.startsWith('/api/v1/voice/'))).toBe(true);
  });

  it('rapid toggling opens the microphone once', async () => {
    const { result } = await ready();
    await act(async () => { void result.current.start(); void result.current.start(); });
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
  });
});

describe('transcription planning against quota', () => {
  const q = (seconds: number, requests = 30, minute = 5) => ({ seconds_remaining: seconds, requests_remaining: requests, minute_requests_remaining: minute, min_seconds_per_request: 10 });
  it('uses live segments only when the quota can absorb several requests', () => {
    expect(planTranscription(q(60), true)).toBe('live');
    expect(planTranscription(q(30), true)).toBe('single');
    expect(planTranscription(q(60, 30, 2), true)).toBe('single');
    expect(planTranscription(q(9), true)).toBeNull();
    expect(planTranscription(q(60), false)).toBe('single');
  });
  it('starts in complete-recording mode when quota is low', async () => {
    config = { ...fastConfig, stt_quota: q(20) };
    const { result } = await ready();
    await act(async () => { await result.current.start(); });
    expect(result.current.mode).toBe('single');
  });
});

describe('complete-recording fallback (no PCM capture)', () => {
  beforeEach(() => { Object.defineProperty(window, 'AudioContext', { configurable: true, value: AnalyserOnlyContext }); });

  it('records once, releases microphone and inserts the final transcript', async () => {
    const { result, draft, unmount } = await ready(makeDraft('typed'));
    await act(async () => { await result.current.start(); });
    expect(result.current.mode).toBe('recorder');
    await act(async () => { result.current.stop(); });
    await waitFor(() => expect(draft.value).toBe('typed spoken words'));
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(result.current.state).toBe('idle');
    unmount();
  });

  it('ignores a late permission grant after cancellation', async () => {
    let resolve!: (stream: MediaStream) => void;
    vi.mocked(navigator.mediaDevices.getUserMedia).mockReturnValue(new Promise<MediaStream>(r => { resolve = r; }));
    const { result, draft } = await ready();
    let pending!: Promise<void>;
    act(() => { pending = result.current.start(); });
    act(() => result.current.cancel());
    await act(async () => { resolve({ getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream); await pending; });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(result.current.state).toBe('idle');
    expect(draft.value).toBe('');
  });

  it('reports permission denial and a missing microphone distinctly', async () => {
    const { result } = await ready();
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValueOnce(Object.assign(new Error('denied'), { name: 'NotAllowedError' }));
    await act(async () => { await result.current.start(); });
    expect(result.current.error).toContain('permission');
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValueOnce(Object.assign(new Error('none'), { name: 'NotFoundError' }));
    await act(async () => { await result.current.start(); });
    expect(result.current.error).toBe('No microphone was found.');
    expect(result.current.state).toBe('idle');
  });
});

describe('browser live recognition (consent based)', () => {
  type Handler = { onresult: ((e: unknown) => void) | null; onerror: ((e: unknown) => void) | null; onend: (() => void) | null; lang: string; interimResults: boolean; continuous: boolean };
  let instance: Handler & { start: () => void; stop: () => void; abort: () => void };
  beforeEach(() => {
    (window as unknown as Json).SpeechRecognition = class {
      lang = ''; interimResults = false; continuous = false; onresult = null; onerror = null; onend = null;
      constructor() { instance = this as never; }
      start() {} stop() { instance.onend?.(); } abort() {}
    };
  });
  const result = (text: string, isFinal: boolean) => Object.assign([{ transcript: text }], { isFinal });

  it('V19 needs consent and an explicit opt-in; never sends audio to both services', async () => {
    const { result: hook } = await ready();
    expect(hook.current.recognitionSupported).toBe(true);
    act(() => hook.current.browserStart());
    expect(hook.current.state).toBe('idle');
    act(() => hook.current.setFallbackConsent(true));
    await act(async () => { await hook.current.start(); });
    expect(hook.current.mode).toBe('live');                     // server path, no recognition object
    act(() => hook.current.discard());
    act(() => hook.current.setBrowserLive(true));
    await act(async () => { await hook.current.start(); });
    expect(hook.current.mode).toBe('browser');
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
    expect(instance.interimResults).toBe(true);
    expect(navigator.language).toBe('en-US');
    expect(instance.lang).toBe('en-IN');                       // Auto on an English browser listens as Indian English
  });

  it('replaces interim words, finalises once and keeps words when recognition ends', async () => {
    const { result: hook, draft } = await ready(makeDraft('Draft'));
    act(() => { hook.current.setFallbackConsent(true); hook.current.setBrowserLive(true); });
    await act(async () => { await hook.current.start(); });
    act(() => instance.onresult?.({ resultIndex: 0, results: [result('hel', false)] }));
    expect(draft.value).toBe('Draft hel');
    act(() => instance.onresult?.({ resultIndex: 0, results: [result('hello wor', false)] }));
    expect(draft.value).toBe('Draft hello wor');
    act(() => instance.onresult?.({ resultIndex: 0, results: [result('hello world', true)] }));
    act(() => instance.onresult?.({ resultIndex: 0, results: [result('hello world', true), result('again', false)] }));
    expect(draft.value).toBe('Draft hello world again');
    act(() => instance.onend?.());
    expect(draft.value).toBe('Draft hello world again');
    expect(hook.current.state).toBe('idle');
    expect(transcribeCalls()).toHaveLength(0);
  });

  it('maps permission and network errors to clear messages', async () => {
    const { result: hook } = await ready();
    act(() => { hook.current.setFallbackConsent(true); hook.current.setBrowserLive(true); });
    await act(async () => { await hook.current.start(); });
    act(() => instance.onerror?.({ error: 'network' }));
    expect(hook.current.error).toMatch(/could not be reached/);
    act(() => instance.onerror?.({ error: 'not-allowed' }));
    expect(hook.current.error).toMatch(/permission denied/);
  });

  it('V20 an unsupported browser keeps using server transcription', async () => {
    delete (window as unknown as Json).SpeechRecognition;
    const { result: hook } = await ready();
    act(() => hook.current.setFallbackConsent(true));
    expect(hook.current.recognitionSupported).toBe(false);
    act(() => hook.current.setBrowserLive(true));
    await act(async () => { await hook.current.start(); });
    expect(hook.current.mode).toBe('live');
  });
});

describe('speech output', () => {
  const speak = vi.fn();
  beforeEach(() => {
    speak.mockReset();
    const voices = [{ voiceURI: 'gb', name: 'GB', lang: 'en-GB', default: true, localService: true }];
    Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
      getVoices: () => voices, speak, cancel: () => {}, speaking: false, addEventListener: () => {}, removeEventListener: () => {},
    } });
    vi.stubGlobal('SpeechSynthesisUtterance', class { text: string; voice: unknown; lang = ''; constructor(t: string) { this.text = t; } });
  });

  it('V17 speaks an English reply with en-GB when no en-IN voice exists', async () => {
    const { result } = await ready();
    act(() => result.current.setFallbackConsent(true));
    act(() => result.current.browserSpeak('m1', 'The pump is fine.'));
    expect(speak).toHaveBeenCalledTimes(1);
    expect(speak.mock.calls[0][0].lang).toBe('en-GB');
    expect(result.current.error).toBe('');
  });

  it('an English reply uses an English voice even when Tamil is chosen for speech input', async () => {
    const { result } = await ready();
    act(() => { result.current.setFallbackConsent(true); result.current.setLanguage('ta'); });
    act(() => result.current.browserSpeak('m1', 'Reorder thresholds are set per SKU.'));
    expect(speak).toHaveBeenCalledTimes(1);
    expect(speak.mock.calls[0][0].lang).toBe('en-GB');
    expect(result.current.error).toBe('');
  });

  it('server speech for an English reply requests en-IN even when Tamil is the input language', async () => {
    vi.stubGlobal('Audio', class { src: string; onended = null; play = vi.fn(async () => {}); pause = vi.fn(); constructor(src: string) { this.src = src; } });
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: () => 'blob:x' });
    replies.push({ body: { audio_chunks: [btoa('one')] } });
    const { result } = await ready();
    act(() => result.current.setLanguage('ta'));
    let body = '';
    vi.mocked(fetch).mockImplementationOnce(async (_p, init) => { body = String(init?.body); return { ok: true, status: 200, json: async () => ({ audio_chunks: [btoa('one')] }) } as Response; });
    await act(async () => { await result.current.play('m1', 'Reorder thresholds are set per SKU.'); });
    expect(JSON.parse(body).language).toBe('en-IN');
  });

  it('V18 a missing Tamil voice is explained, offers a choice and leaves the microphone available', async () => {
    const { result } = await ready();
    act(() => result.current.setFallbackConsent(true));
    act(() => result.current.browserSpeak('m1', 'பம்ப் சரியாக உள்ளது'));
    expect(speak).not.toHaveBeenCalled();
    expect(result.current.error).toMatch(/No Tamil voice is installed/);
    expect(result.current.voiceChoiceNeeded).toBe(true);
    expect(result.current.inputAvailable).toBe(true);
  });

  it('V22 plays chunks in sequence and replays cached audio without another request', async () => {
    class Player {
      static current: Player;
      src: string; paused = true; onended: (() => void) | null = null;
      constructor(src: string) { this.src = src; Player.current = this; }
      play = vi.fn(async () => { this.paused = false; });
      pause = vi.fn(() => { this.paused = true; });
    }
    vi.stubGlobal('Audio', Player);
    const create = vi.fn().mockReturnValueOnce('blob:first').mockReturnValueOnce('blob:second');
    const revoke = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: create });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: revoke });
    replies.push({ body: { audio_chunks: [btoa('one'), btoa('two')] } });
    const { result, unmount } = await ready();
    await act(async () => { await result.current.play('message', 'நன்றி'); });
    const synth = calls.filter(c => c.path.endsWith('synthesize/'));
    expect(synth).toHaveLength(1);
    expect(Player.current.src).toBe('blob:first');
    act(() => Player.current.onended?.());
    expect(Player.current.src).toBe('blob:second');
    act(() => result.current.stopPlayback());
    await act(async () => { await result.current.play('message', 'நன்றி'); });
    expect(calls.filter(c => c.path.endsWith('synthesize/'))).toHaveLength(1);
    unmount();
    expect(revoke).toHaveBeenCalledTimes(2);
  });
});

describe('speech vocabulary in the recognizers', () => {
  type Fake = {
    lang: string; maxAlternatives: number; phrases: { phrase: string }[];
    onresult: ((e: unknown) => void) | null; onerror: ((e: unknown) => void) | null; onend: (() => void) | null;
  };
  let built: Fake[];
  beforeEach(() => {
    built = [];
    (window as unknown as Json).SpeechRecognition = class {
      lang = ''; interimResults = false; continuous = false; maxAlternatives = 1; phrases: unknown[] = [];
      onresult = null; onerror = null; onend: (() => void) | null = null;
      constructor() { built.push(this as never); }
      start() {} stop() { this.onend?.(); } abort() {}
    };
    (window as unknown as Json).SpeechRecognitionPhrase = class {
      phrase: string; boost: number;
      constructor(phrase: string, boost: number) { this.phrase = phrase; this.boost = boost; }
    };
    vocabulary = {
      phrases: [{ phrase: 'CALDIM', boost: 3 }],
      corrections: [{ canonical: 'CALDIM', kind: 'company', in_scope: true, aliases: [], alternatives: ['calcium'], ordinary_cues: ['food'] }],
    };
  });
  afterEach(() => { delete (window as unknown as Json).SpeechRecognitionPhrase; });
  const heard = (text: string, isFinal: boolean) => ({ resultIndex: 0, results: [Object.assign([{ transcript: text }], { isFinal })] });

  async function listening(draft = makeDraft()) {
    const hook = await ready(draft);
    await waitFor(() => expect(calls.some(c => c.path.includes('vocabulary/'))).toBe(true));
    await act(async () => {});
    act(() => hook.result.current.setFallbackConsent(true));
    act(() => hook.result.current.setBrowserLive(true));
    await act(async () => { await hook.result.current.start(); });
    return hook;
  }

  it('V01/V11 biases where supported and carries on without phrases when rejected', async () => {
    const { result } = await listening();
    expect(built[0].phrases.map(p => p.phrase)).toEqual(['CALDIM']);
    expect(built[0].maxAlternatives).toBe(3);
    act(() => built[0].onerror?.({ error: 'phrases-not-supported' }));
    expect(built).toHaveLength(2);
    expect(built[1].phrases).toEqual([]);
    expect(result.current.state).toBe('recording');
    expect(result.current.error).toBe('');
  });

  it('V13/V14 corrects final words once, keeps typed text and lets the visitor undo', async () => {
    const { result, draft } = await listening(makeDraft('Hello.'));
    act(() => built[0].onresult?.(heard('show calcium', false)));
    expect(draft.value).toBe('Hello. show calcium');                  // interim words are shown as heard
    act(() => built[0].onresult?.(heard('show calcium products', true)));
    act(() => built[0].onresult?.(heard('show calcium products', true)));
    expect(draft.value).toBe('Hello. show CALDIM products');
    expect(result.current.fixes).toEqual([{ from: 'calcium', to: 'CALDIM', applied: true }]);
    draft.value = 'Hello. show CALDIM products please';
    act(() => result.current.resolveFix(0, true));
    expect(draft.value).toBe('Hello. show calcium products please');
    expect(result.current.fixes).toEqual([]);
    expect(calls.every(c => c.path.startsWith('/api/v1/voice/'))).toBe(true);   // V15: no chat request
  });

  it('applies the same correction to server transcripts and sends no extra audio', async () => {
    const { result, draft } = await ready();
    await waitFor(() => expect(calls.some(c => c.path.includes('vocabulary/'))).toBe(true));
    await act(async () => {});
    replies.push({ body: { transcript: 'tell me about calcium products', language: 'en' } });
    await act(async () => { await result.current.start(); });
    feed(0.1, 6); act(() => result.current.stop());
    await waitFor(() => expect(result.current.state).toBe('idle'));
    expect(draft.value).toBe('tell me about CALDIM products');
    expect(transcribeCalls()).toHaveLength(1);
  });

  it('remembers the language choice for this visitor session only', async () => {
    const first = await ready();
    act(() => first.result.current.setLanguage('ta'));
    first.unmount();
    expect((await ready()).result.current.language).toBe('ta');
    sessionStorage.clear();
    expect((await ready()).result.current.language).toBe('auto');
  });
});
