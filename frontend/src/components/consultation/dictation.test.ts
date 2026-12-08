import { describe, expect, it } from 'vitest';
import { DictationSession, VoiceActivityDetector, encodeWav, type Segment } from './dictation';
import { appendFinal, begin, cancelValue, dedupeOverlap, render, setInterim, sync } from './liveDraft';
import { detectScriptLanguage, resolveVoice } from './voiceOutput';

const RATE = 16000; const FRAME = 1600; // 100 ms frames
const frame = (amp: number) => new Float32Array(FRAME).fill(amp);
const vad = { initialSilenceMs: 1000, endSilenceMs: 800, pauseMs: 300, minRms: 0.012, onsetMs: 150 };

function session(live = true, segment = { minMs: 500, maxMs: 2000, overlapMs: 200 }) {
  const segments: Segment[] = []; const finished: string[] = [];
  const s = new DictationSession({ sampleRate: RATE, live, vad, segment, maxMs: 30000,
    onSegment: seg => segments.push(seg), onFinish: reason => finished.push(reason) });
  const feed = (amp: number, n: number) => { for (let i = 0; i < n; i++) s.push(frame(amp)); };
  return { s, segments, finished, feed };
}

describe('voice activity detection', () => {
  it('needs sustained voiced input before counting speech (clicks are ignored)', () => {
    const d = new VoiceActivityDetector(vad);
    d.push(0.2, 100); d.push(0, 100);
    expect(d.heard).toBe(false);
    d.push(0.2, 100); d.push(0.2, 100);
    expect(d.heard).toBe(true);
  });
  it('steady background noise below the floor is never speech', () => {
    const d = new VoiceActivityDetector(vad);
    for (let i = 0; i < 50; i++) d.push(0.008, 100);
    expect(d.heard).toBe(false);
    expect(d.verdict()).toBe('no-speech');
  });
  it('raises its threshold after learning a noisy room', () => {
    const d = new VoiceActivityDetector(vad);
    const before = d.threshold();
    for (let i = 0; i < 60; i++) d.push(0.011, 100);
    expect(d.threshold()).toBeGreaterThan(before);
  });
});

describe('segmentation', () => {
  it('V07 a short pause continues recording; V08 sustained silence ends it', () => {
    const { feed, finished } = session(false);
    feed(0.1, 5); feed(0, 6); feed(0.1, 5);
    expect(finished).toEqual([]);
    feed(0, 8);
    expect(finished).toEqual(['silence']);
  });
  it('V09 silence-only input ends with no-speech and emits no audio', () => {
    const { feed, finished, segments } = session();
    feed(0, 11);
    expect(finished).toEqual(['no-speech']);
    expect(segments).toHaveLength(0);
  });
  it('cuts a live segment at a natural pause after the minimum length, in order', () => {
    const { feed, segments, s } = session();
    feed(0.1, 6); feed(0, 3);
    expect(segments.map(x => [x.index, x.final, x.overlap])).toEqual([[0, false, false]]);
    feed(0.1, 6); s.finish('manual');
    expect(segments.map(x => [x.index, x.final, x.voiced])).toEqual([[0, false, true], [1, true, true]]);
  });
  it('closes with an unvoiced final segment when only silence follows the last cut', () => {
    const { feed, segments } = session();
    feed(0.1, 6); feed(0, 8);
    expect(segments.map(x => [x.final, x.voiced])).toEqual([[false, true], [true, false]]);
  });
  it('forces a cut at the maximum length with an overlap marker', () => {
    const { feed, segments, s } = session();
    feed(0.1, 21);                                   // continuous speech, no pause
    expect(segments).toHaveLength(1);
    expect(segments[0].overlap).toBe(false);
    feed(0.1, 3); s.finish('manual');
    expect(segments).toHaveLength(2);
    expect(segments[1].overlap).toBe(true);
    expect(segments[1].startSample).toBe(segments[0].startSample + RATE * 2 - RATE * 0.2);
  });
  it('trims long leading and trailing silence from what is uploaded', () => {
    const { feed, segments, s } = session(false);
    feed(0, 5); feed(0.1, 5); s.finish('manual');
    // 500 ms speech + 300 ms lead-in pad = 800 ms, not the full 1000 ms.
    expect(segments[0].samples.length).toBe(RATE * 0.8);
  });
  it('fallback audio covers the rest of the recording from a failed segment', () => {
    const { feed, segments, s } = session();
    feed(0.1, 6); feed(0, 3); feed(0.1, 6);
    expect(s.audioFrom(segments[0].startSample).length).toBeGreaterThan(segments[0].samples.length);
  });
  it('single mode never cuts before the end', () => {
    const { feed, segments, s } = session(false);
    feed(0.1, 6); feed(0, 3); feed(0.1, 25); s.finish('manual');
    expect(segments).toHaveLength(1);
    expect(segments[0].final).toBe(true);
  });
});

describe('wav encoding', () => {
  it('produces a 16 kHz mono 16-bit RIFF file', async () => {
    const blob = encodeWav(new Float32Array(48000).fill(0.5), 48000);
    const view = new DataView(await blob.arrayBuffer());
    expect(String.fromCharCode(...new Uint8Array(await blob.slice(0, 4).arrayBuffer()))).toBe('RIFF');
    expect([view.getUint16(22, true), view.getUint32(24, true), view.getUint16(34, true)]).toEqual([1, 16000, 16]);
    expect(view.getUint32(40, true)).toBe(32000);
    expect(view.getInt16(44, true)).toBeGreaterThan(16000);
  });
});

describe('draft management', () => {
  it('V12 appends to typed text and keeps edits made during dictation', () => {
    let d = begin('Existing');
    d = appendFinal(d, 'hello');
    expect(render(d)).toBe('Existing hello');
    d = appendFinal(sync(d, 'Existing hello, edited'), 'world');
    expect(render(d)).toBe('Existing hello, edited world');
  });
  it('replaces interim words instead of appending them', () => {
    let d = begin('Draft');
    d = setInterim(d, 'hel'); d = setInterim(d, 'hello wor');
    expect(render(d)).toBe('Draft hello wor');
    d = appendFinal(d, 'hello world');
    expect(render(d)).toBe('Draft hello world');
  });
  it('V13 cancel restores the pre-recording draft, or keeps the user edits', () => {
    const d = appendFinal(begin('Draft'), 'spoken');
    expect(cancelValue(d, d.applied)).toBe('Draft');
    expect(cancelValue(d, 'Draft spoken, fixed')).toBe('Draft spoken, fixed');
  });
  it('V11 removes words repeated across an overlapping boundary', () => {
    expect(dedupeOverlap('the motor runs hot', 'runs hot under load.', 1)).toBe('under load.');
    expect(dedupeOverlap('Check the pump.', 'the pump, then the valve', 2)).toBe('then the valve');
    expect(dedupeOverlap('it is very', 'very good', 2)).toBe('very good');       // one repeated word kept at a pause
    expect(dedupeOverlap('', 'fresh text', 1)).toBe('fresh text');
  });
  it('V06 mixed Tamil and English text is kept as spoken', () => {
    const mixed = 'இந்த machine-ல downtime report வேணும்';
    expect(render(appendFinal(begin(''), mixed))).toBe(mixed);
    expect(dedupeOverlap('report வேணும்', 'வேணும் please', 1)).toBe('please');
  });
});

describe('output voice resolution', () => {
  const v = (name: string, lang: string, isDefault = false) => ({ voiceURI: name, name, lang, default: isDefault, localService: true });
  it('V17 falls back from en-IN to another English voice, preferring the device default', () => {
    expect(resolveVoice([v('US', 'en-US'), v('GB', 'en_GB', true)], 'en-IN')).toEqual({ voice: v('GB', 'en_GB', true), match: 'language' });
    expect(resolveVoice([v('US', 'en-US'), v('IN', 'en-IN')], 'en-IN').match).toBe('exact');
  });
  it('never claims an English voice can speak Tamil; an explicit user choice is honoured', () => {
    const voices = [v('US', 'en-US', true)];
    expect(resolveVoice(voices, 'ta-IN')).toEqual({ voice: null, match: null });
    expect(resolveVoice(voices, 'ta-IN', 'US').match).toBe('user');
  });
  it('detects the reply language from its script', () => {
    expect(detectScriptLanguage('வணக்கம், the pump is fine')).toBe('ta');
    expect(detectScriptLanguage('नमस्ते')).toBe('hi');
    expect(detectScriptLanguage('ನಮಸ್ಕಾರ')).toBe('kn');
    expect(detectScriptLanguage('Hello')).toBe('en');
  });
});
