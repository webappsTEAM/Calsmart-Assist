// @vitest-environment jsdom
import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useVoice } from './useVoice';

class Recorder {
  static current: Recorder;
  state: 'inactive' | 'recording' = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  constructor() { Recorder.current = this; }
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['audio']) });
    this.onstop?.();
  }
}

describe('voice capture lifecycle', () => {
  const stopTrack = vi.fn();
  const transcript = vi.fn();
  beforeEach(() => {
    vi.clearAllMocks();
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true });
    Object.defineProperty(window, 'MediaRecorder', { value: Recorder, configurable: true });
    Object.defineProperty(window, 'AudioContext', { configurable: true, value: class {
      createAnalyser() { return { fftSize: 32, getByteTimeDomainData: () => {} }; }
      createMediaStreamSource() { return { connect: () => {} }; }
      close() { return Promise.resolve(); }
    } });
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: {
      getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] }),
    } });
    vi.stubGlobal('fetch', vi.fn().mockImplementation((path: string) => Promise.resolve({
      ok: true, json: () => Promise.resolve(path.endsWith('config/')
        ? { enabled: true, max_seconds: 30, browser_fallback_enabled: true }
        : { transcript: 'spoken words' }),
    })));
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('records once, releases microphone and inserts the final transcript', async () => {
    const { result, unmount } = renderHook(() => useVoice('token', 'conversation', transcript));
    await waitFor(() => expect(result.current.enabled).toBe(true));
    await act(async () => { await result.current.start(); });
    expect(result.current.state).toBe('recording');
    await act(async () => { result.current.stop(); });
    await waitFor(() => expect(transcript).toHaveBeenCalledWith('spoken words'));
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(result.current.state).toBe('idle');
    unmount();
  });

  it('ignores a late permission grant after cancellation', async () => {
    let resolve!: (stream: MediaStream) => void;
    vi.mocked(navigator.mediaDevices.getUserMedia).mockReturnValue(new Promise<MediaStream>(r => { resolve = r; }));
    const { result } = renderHook(() => useVoice('token', 'conversation', transcript));
    await waitFor(() => expect(result.current.enabled).toBe(true));
    let pending!: Promise<void>;
    act(() => { pending = result.current.start(); });
    act(() => result.current.cancel());
    await act(async () => { resolve({ getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream); await pending; });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(result.current.state).toBe('idle');
    expect(transcript).not.toHaveBeenCalled();
  });

  it('reports permission denial and retains typed-chat control', async () => {
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValue(new Error('denied'));
    const { result } = renderHook(() => useVoice('token', 'conversation', transcript));
    await waitFor(() => expect(result.current.enabled).toBe(true));
    await act(async () => { await result.current.start(); });
    expect(result.current.state).toBe('idle');
    expect(result.current.error).toContain('permission');
  });

  it('prevents repeated capture and discards a grant after a conversation switch', async () => {
    let resolve!: (stream: MediaStream) => void;
    const getMedia = vi.mocked(navigator.mediaDevices.getUserMedia);
    getMedia.mockReturnValue(new Promise<MediaStream>(r => { resolve = r; }));
    const { result, rerender } = renderHook(({ conversation }) => useVoice('token', conversation, transcript), { initialProps: { conversation: 'a' } });
    await waitFor(() => expect(result.current.enabled).toBe(true));
    let first!: Promise<void>;
    act(() => { first = result.current.start(); void result.current.start(); });
    expect(getMedia).toHaveBeenCalledTimes(1);
    rerender({ conversation: 'b' });
    await act(async () => { resolve({ getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream); await first; });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(transcript).not.toHaveBeenCalled();
  });

  it('requires explicit browser speech consent', async () => {
    const { result } = renderHook(() => useVoice('token', 'conversation', transcript));
    await waitFor(() => expect(result.current.fallbackAvailable).toBe(true));
    act(() => result.current.browserStart());
    expect(result.current.state).toBe('idle');
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled();
    act(() => result.current.setFallbackConsent(true));
    act(() => result.current.browserStart());
    expect(result.current.error).toContain('requires an explicit language');
  });

  it('plays chunks in sequence and replays cached audio without another request', async () => {
    class Player {
      static current: Player;
      src: string;
      paused = true;
      onended: (() => void) | null = null;
      constructor(src: string) { this.src = src; Player.current = this; }
      play = vi.fn(async () => { this.paused = false; });
      pause = vi.fn(() => { this.paused = true; });
    }
    vi.stubGlobal('Audio', Player);
    const create = vi.fn().mockReturnValueOnce('blob:first').mockReturnValueOnce('blob:second');
    const revoke = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: create });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: revoke });
    const fetchMock = vi.fn().mockImplementation((path: string) => Promise.resolve({
      ok: true, json: () => Promise.resolve(path.endsWith('config/')
        ? { enabled: true, max_seconds: 30 }
        : { audio_chunks: [btoa('one'), btoa('two')] }),
    }));
    vi.stubGlobal('fetch', fetchMock);
    const { result, unmount } = renderHook(() => useVoice('token', 'conversation', transcript));
    await waitFor(() => expect(result.current.enabled).toBe(true));
    await act(async () => { await result.current.play('message'); });
    expect(Player.current.src).toBe('blob:first');
    act(() => Player.current.onended?.());
    expect(Player.current.src).toBe('blob:second');
    act(() => result.current.stopPlayback());
    await act(async () => { await result.current.play('message'); });
    expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith('synthesize/'))).toHaveLength(1);
    unmount();
    expect(revoke).toHaveBeenCalledTimes(2);
  });
});
