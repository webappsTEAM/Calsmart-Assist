// @vitest-environment jsdom
// V01-V15 (unit): session-level "Automatically speak responses".
import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ConversationMessage } from '../../types';
import { isSpeakable, useAutoSpeak, type AutoSpeakVoice } from './autoSpeak';
import { resolveVoice } from './voiceOutput';

function makeVoice(overrides: Partial<AutoSpeakVoice> = {}): AutoSpeakVoice {
  const voice: AutoSpeakVoice = {
    enabled: true, serverSpeech: true, fallbackAvailable: true, fallbackConsent: false, state: 'idle',
    setFallbackConsent: vi.fn((on: boolean) => { voice.fallbackConsent = on; }),
    play: vi.fn(), browserSpeak: vi.fn(), stopPlayback: vi.fn(), speakText: vi.fn(async () => true),
    ...overrides,
  };
  return voice;
}

const msg = (id: string, extra: Partial<ConversationMessage> = {}): ConversationMessage =>
  ({ id, role: 'assistant', content: `Reply ${id}`, created_at: '2026-12-07T10:00:00Z', ...extra });

type Props = { token: string; conv: string; messages: ConversationMessage[]; voice: AutoSpeakVoice };
function setup(initial: Partial<Props> = {}) {
  const props: Props = { token: 'tok-1', conv: 'c1', messages: [], voice: makeVoice(), ...initial };
  const hook = renderHook((p: Props) => useAutoSpeak(p.token, p.conv, p.messages, p.voice), { initialProps: props });
  const update = (next: Partial<Props>) => { Object.assign(props, next); hook.rerender({ ...props }); };
  return { hook, props, update };
}

beforeEach(() => { sessionStorage.clear(); });

describe('automatic speech of responses', () => {
  it('V01 offers the setting only when speech output is possible and not yet decided', () => {
    expect(setup().hook.result.current.shouldOffer).toBe(true);
    expect(setup({ voice: makeVoice({ enabled: false }) }).hook.result.current.shouldOffer).toBe(false);
    expect(setup({ voice: makeVoice({ serverSpeech: false, fallbackAvailable: false }) }).hook.result.current.shouldOffer).toBe(false);
    const { hook } = setup();
    act(() => { hook.result.current.disable(); });
    expect(hook.result.current.shouldOffer).toBe(false);
  });

  it('V02 browser speech consent is only given by turning the setting on', () => {
    const voice = makeVoice({ serverSpeech: false });
    const { hook } = setup({ voice });
    expect(voice.setFallbackConsent).not.toHaveBeenCalled();
    expect(hook.result.current.needsBrowserConsent).toBe(true);
    act(() => { hook.result.current.enable(); });
    expect(voice.setFallbackConsent).toHaveBeenCalledWith(true);
    expect(hook.result.current.enabled).toBe(true);
  });

  it('V03 nothing is spoken before the visitor turns the setting on', () => {
    const { hook, props, update } = setup();
    act(() => { hook.result.current.baseline('c1', []); });
    update({ messages: [msg('m1')] });
    expect(props.voice.play).not.toHaveBeenCalled();
  });

  it('V04 speaks each new completed reply once, keyed by message id (polling and re-renders do not repeat it)', () => {
    const { hook, props, update } = setup();
    act(() => { hook.result.current.enable(); hook.result.current.baseline('c1', []); });
    update({ messages: [msg('m1')] });
    update({ messages: [msg('m1', { content: 'Reply m1 (polled again)' })] });
    update({ messages: [msg('m1')] });
    expect(props.voice.play).toHaveBeenCalledTimes(1);
    expect(props.voice.play).toHaveBeenCalledWith('m1', 'Reply m1');
  });

  it('P17 speaks the concise narration when the server supplied one; the full answer stays on screen', () => {
    const { hook, props, update } = setup();
    act(() => { hook.result.current.enable(); hook.result.current.baseline('c1', []); });
    update({ messages: [msg('m1', { content: '### Long structured answer | a | b |', speech_text: 'Short spoken summary.' })] });
    expect(props.voice.play).toHaveBeenCalledWith('m1', 'Short spoken summary.');
  });

  it('V05 history and refresh are never replayed', () => {
    sessionStorage.setItem('caldim_autospeak:tok-1', 'on');
    const history = [msg('h1'), msg('h2')];
    const { hook, props, update } = setup({ messages: [] });
    expect(hook.result.current.enabled).toBe(true);   // the session choice survives a refresh
    act(() => { hook.result.current.baseline('c1', history); });
    update({ messages: history });
    expect(props.voice.play).not.toHaveBeenCalled();
    update({ messages: [...history, msg('n1')] });
    expect(props.voice.play).toHaveBeenCalledWith('n1', 'Reply n1');
  });

  it('V06 never speaks loading, failed, cancelled, fallback or local placeholder messages', () => {
    expect(isSpeakable(msg('ok'))).toBe(true);
    for (const bad of [msg('e', { is_error: true }), msg('f', { is_fallback: true }), msg('q', { queue_status: 'processing' }),
      msg('x', { queue_status: 'failed' }), msg('temp-1'), msg('initial-c1'), msg('u', { role: 'user' }),
      msg('m', { metadata: { is_error: true } }), msg('blank', { content: '  ' })]) {
      expect(isSpeakable(bad)).toBe(false);
    }
  });

  it('V07 a fresh product introduction is spoken once when enabled, never when the setting is off', () => {
    const on = setup();
    act(() => { on.hook.result.current.enable(); on.hook.result.current.allowOnce('intro'); });
    act(() => { on.hook.result.current.baseline('c1', [msg('intro', { is_product_introduction: true })]); });
    on.update({ messages: [msg('intro', { is_product_introduction: true })] });
    expect(on.props.voice.play).toHaveBeenCalledWith('intro', 'Reply intro');

    const off = setup({ token: 'tok-2' });
    act(() => { off.hook.result.current.allowOnce('intro2'); off.hook.result.current.baseline('c1', [msg('intro2')]); });
    off.update({ messages: [msg('intro2')] });
    act(() => { off.hook.result.current.enable(); });
    off.update({ messages: [msg('intro2')] });
    expect(off.props.voice.play).not.toHaveBeenCalled();
  });

  it('V08 uses server speech when available, otherwise consented browser speech', () => {
    const server = setup();
    act(() => { server.hook.result.current.enable(); server.hook.result.current.baseline('c1', []); });
    server.update({ messages: [msg('s1')] });
    expect(server.props.voice.play).toHaveBeenCalled();
    expect(server.props.voice.browserSpeak).not.toHaveBeenCalled();

    const browser = setup({ token: 'tok-3', voice: makeVoice({ serverSpeech: false }) });
    act(() => { browser.hook.result.current.enable(); browser.hook.result.current.baseline('c1', []); });
    browser.update({ messages: [msg('b1')], voice: browser.props.voice });
    expect(browser.props.voice.browserSpeak).toHaveBeenCalledWith('b1', 'Reply b1');
    expect(browser.props.voice.play).not.toHaveBeenCalled();
  });

  it('V09 never interrupts the microphone', () => {
    const voice = makeVoice({ state: 'recording' });
    const { hook, update } = setup({ voice });
    act(() => { hook.result.current.enable(); hook.result.current.baseline('c1', []); });
    update({ messages: [msg('r1')] });
    expect(voice.play).not.toHaveBeenCalled();
    voice.state = 'idle';
    update({ messages: [msg('r1')] });
    expect(voice.play).not.toHaveBeenCalled();   // not replayed after the recording either
  });

  it('V10 never overlaps: only the latest of several new replies is spoken', () => {
    const { hook, props, update } = setup();
    act(() => { hook.result.current.enable(); hook.result.current.baseline('c1', []); });
    update({ messages: [msg('a'), msg('b'), msg('c')] });
    expect(props.voice.play).toHaveBeenCalledTimes(1);
    expect(props.voice.play).toHaveBeenCalledWith('c', 'Reply c');
  });

  it('V11 switching conversations never speaks messages that are still on screen from the previous one', () => {
    const { hook, props, update } = setup();
    act(() => { hook.result.current.enable(); hook.result.current.baseline('c1', [msg('old')]); });
    update({ messages: [msg('old')] });
    update({ conv: 'c2', messages: [msg('old'), msg('old2')] });
    expect(props.voice.play).not.toHaveBeenCalled();
    act(() => { hook.result.current.baseline('c2', [msg('h')]); });
    update({ messages: [msg('h')] });
    expect(props.voice.play).not.toHaveBeenCalled();
    update({ messages: [msg('h'), msg('new')] });
    expect(props.voice.play).toHaveBeenCalledWith('new', 'Reply new');
  });

  it('V12 withdrawing browser consent turns automatic speech off', () => {
    const voice = makeVoice({ serverSpeech: false });
    const { hook, update } = setup({ voice });
    act(() => { hook.result.current.enable(); });
    expect(hook.result.current.enabled).toBe(true);
    update({ voice: { ...voice, fallbackConsent: false } });
    expect(hook.result.current.enabled).toBe(false);
    expect(sessionStorage.getItem('caldim_autospeak:tok-1')).toBe('off');
  });

  it('V13 turning the setting off stops any audio', () => {
    const { hook, props } = setup();
    act(() => { hook.result.current.enable(); hook.result.current.disable(); });
    expect(props.voice.stopPlayback).toHaveBeenCalled();
    expect(hook.result.current.enabled).toBe(false);
  });

  it('V14 the closing message is spoken once, only when enabled with consent, and is time-bounded', async () => {
    const voice = makeVoice({ serverSpeech: false });
    const { hook } = setup({ voice });
    expect(await hook.result.current.speakClosing('Thank you')).toBe(false);
    act(() => { hook.result.current.enable(); });
    const { result } = hook;
    await act(async () => { await result.current.speakClosing('Thank you for exploring CALDIM.', 5000); });
    expect(voice.speakText).toHaveBeenCalledWith('Thank you for exploring CALDIM.', 5000);
    expect(voice.speakText).toHaveBeenCalledTimes(1);
  });

  it('V15 the setting is per session and voices resolve exact → language → user choice', () => {
    const first = setup();
    act(() => { first.hook.result.current.enable(); });
    expect(sessionStorage.getItem('caldim_autospeak:tok-1')).toBe('on');
    first.update({ token: 'tok-new' });
    expect(first.hook.result.current.enabled).toBe(false);
    const v = (uri: string, lang: string, isDefault = false) => ({ voiceURI: uri, name: uri, lang, default: isDefault, localService: true });
    const voices = [v('US', 'en-US'), v('IN', 'en-IN'), v('GB', 'en-GB', true), v('HI', 'hi-IN')];
    expect(resolveVoice(voices, 'en-IN').voice?.voiceURI).toBe('IN');
    expect(resolveVoice(voices.filter(x => x.voiceURI !== 'IN'), 'en-IN').voice?.voiceURI).toBe('GB');
    expect(resolveVoice(voices, 'en-IN', 'US')).toEqual({ voice: voices[0], match: 'user' });   // chosen, same language
    expect(resolveVoice(voices, 'en-IN', 'HI').voice?.voiceURI).toBe('IN');                       // other language: automatic wins
    expect(resolveVoice(voices, 'ta-IN', 'HI')).toEqual({ voice: voices[3], match: 'user' });     // nothing else: user's choice
    expect(resolveVoice(voices, 'ta-IN')).toEqual({ voice: null, match: null });
  });
});
