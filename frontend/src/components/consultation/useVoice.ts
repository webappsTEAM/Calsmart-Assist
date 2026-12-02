import { useCallback, useEffect, useRef, useState } from 'react';

type State = 'idle' | 'permission' | 'recording' | 'processing';
type BrowserRecognition = {
  lang: string; interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null; onend: (() => void) | null;
  start: () => void; stop: () => void; abort: () => void;
};

export function useVoice(token: string, conversationId: string, onTranscript: (text: string) => void) {
  const [enabled, setEnabled] = useState(false);
  const [fallbackAvailable, setFallbackAvailable] = useState(false);
  const [fallbackConsent, setFallbackConsent] = useState(false);
  const [state, setState] = useState<State>('idle');
  const [error, setError] = useState('');
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const [language, setLanguage] = useState('auto');
  const [playing, setPlaying] = useState('');
  const [browserPlaying, setBrowserPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const [loading, setLoading] = useState('');
  const recorder = useRef<MediaRecorder | null>(null);
  const recognition = useRef<BrowserRecognition | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const context = useRef<AudioContext | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const urls = useRef<string[]>([]);
  const cachedMessage = useRef('');
  const chunkIndex = useRef(0);
  const busy = useRef(false);
  const abort = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const speechGeneration = useRef(0);
  const limit = useRef(30);
  const transcriptCallback = useRef(onTranscript);
  transcriptCallback.current = onTranscript;

  useEffect(() => { setFallbackConsent(false); }, [token]);

  const stopPlayback = useCallback(() => {
    speechGeneration.current++;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    audio.current?.pause();
    if (audio.current) audio.current.onended = null;
    audio.current = null;
    chunkIndex.current = 0;
    setPlaying(''); setBrowserPlaying(false); setPaused(false); setLoading('');
  }, []);
  const clearAudio = useCallback(() => {
    stopPlayback();
    urls.current.forEach(URL.revokeObjectURL);
    urls.current = [];
    cachedMessage.current = '';
  }, [stopPlayback]);
  const releaseCapture = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    void context.current?.close(); context.current = null;
    setLevel(0);
  }, []);
  const cancel = useCallback(() => {
    generation.current++;
    abort.current?.abort(); abort.current = null;
    recognition.current?.abort(); recognition.current = null;
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop();
    recorder.current = null;
    busy.current = false;
    releaseCapture(); setState('idle'); setSeconds(0);
  }, [releaseCapture]);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/v1/voice/config/', { headers: { 'X-Session-Token': token }, signal: controller.signal })
      .then(r => r.ok ? r.json() : Promise.reject()).then(config => {
        if (!controller.signal.aborted) { setEnabled(Boolean(config.enabled)); setFallbackAvailable(Boolean(config.browser_fallback_enabled)); limit.current = config.max_seconds || 30; }
      }).catch(() => { if (!controller.signal.aborted) setEnabled(false); });
    return () => { controller.abort(); cancel(); clearAudio(); };
  }, [token, conversationId, cancel, clearAudio]);

  const start = async () => {
    if (!enabled || state !== 'idle' || busy.current) return;
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Microphone recording requires a secure origin and a supported browser.'); return;
    }
    busy.current = true; abort.current?.abort(); stopPlayback(); setError(''); setState('permission');
    const version = ++generation.current;
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true } });
      if (version !== generation.current) { media.getTracks().forEach(t => t.stop()); return; }
      stream.current = media;
      const ctx = new AudioContext(); context.current = ctx;
      const analyser = ctx.createAnalyser(); ctx.createMediaStreamSource(media).connect(analyser);
      const samples = new Uint8Array(analyser.fftSize);
      const instance = new MediaRecorder(media); recorder.current = instance;
      const chunks: Blob[] = [];
      instance.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      instance.onstop = async () => {
        if (version !== generation.current) return;
        releaseCapture();
        setState('processing');
        const controller = new AbortController(); abort.current = controller;
        const form = new FormData();
        form.append('audio', new Blob(chunks, { type: instance.mimeType }), 'recording');
        form.append('conversation_id', conversationId); form.append('request_id', crypto.randomUUID());
        form.append('language', language);
        try {
          const res = await fetch('/api/v1/voice/transcribe/', { method: 'POST', headers: { 'X-Session-Token': token }, body: form, signal: controller.signal });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || 'Transcription failed.');
          if (version === generation.current) transcriptCallback.current(data.transcript);
        } catch (e) { if (version === generation.current) setError(e instanceof Error ? e.message : 'Transcription failed.'); }
        finally { if (version === generation.current) { busy.current = false; setState('idle'); abort.current = null; } }
      };
      instance.start(); setState('recording'); setSeconds(0);
      const started = Date.now();
      timer.current = setInterval(() => {
        analyser.getByteTimeDomainData(samples);
        const rms = Math.sqrt(samples.reduce((sum, n) => sum + ((n - 128) / 128) ** 2, 0) / samples.length);
        setLevel(Math.min(1, rms * 5));
        const elapsed = (Date.now() - started) / 1000; setSeconds(Math.floor(elapsed));
        if (elapsed >= Math.max(1, limit.current - 0.5) && instance.state === 'recording') instance.stop();
      }, 100);
    } catch {
      if (version === generation.current) { busy.current = false; releaseCapture(); setState('idle'); setError('Microphone permission denied or device unavailable.'); }
    }
  };
  const stop = () => { if (recognition.current) recognition.current.stop(); else if (recorder.current?.state === 'recording') recorder.current.stop(); };
  const browserStart = () => {
    if (!fallbackAvailable || !fallbackConsent || busy.current) return;
    const browser = window as unknown as { SpeechRecognition?: new () => BrowserRecognition; webkitSpeechRecognition?: new () => BrowserRecognition };
    const Constructor = browser.SpeechRecognition || browser.webkitSpeechRecognition;
    if (!Constructor || language === 'auto') { setError('Browser recognition is unavailable, or requires an explicit language selection.'); return; }
    abort.current?.abort(); abort.current = null; stopPlayback(); setError('');
    const version = ++generation.current;
    const instance = new Constructor(); recognition.current = instance;
    instance.lang = `${language}-IN`; instance.interimResults = false;
    instance.onresult = event => {
      if (version === generation.current) {
        const text = Array.from(event.results).map(result => result[0]?.transcript || '').join(' ').trim();
        if (text) transcriptCallback.current(text); else setError('No speech detected.');
      }
    };
    instance.onerror = () => { if (version === generation.current) setError('Browser speech recognition failed or permission was denied.'); };
    instance.onend = () => { if (version === generation.current) { releaseCapture(); recognition.current = null; busy.current = false; setState('idle'); } };
    try { busy.current = true; setState('recording'); instance.start(); timer.current = setInterval(() => instance.stop(), limit.current * 1000); }
    catch { busy.current = false; recognition.current = null; setState('idle'); setError('Browser speech recognition could not start.'); }
  };
  const browserStop = () => { recognition.current?.stop(); };
  const browserSpeak = (messageId: string, markdown: string) => {
    if (!fallbackAvailable || !fallbackConsent || !('speechSynthesis' in window)) { setError('Browser speech is not enabled or supported.'); return; }
    const locale = `${language === 'auto' ? 'en' : language}-IN`;
    const selected = window.speechSynthesis.getVoices().find(item => item.lang.toLowerCase() === locale.toLowerCase());
    if (!selected) { setError(`No browser voice is available for ${locale}.`); return; }
    cancel(); stopPlayback();
    const text = markdown.replace(/```[\s\S]*?```/g, ' ').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/https?:\/\/\S+/g, ' ').replace(/[#*_`>|~]/g, ' ').trim();
    if (!text) { setError('There is no readable text to speak.'); return; }
    const utterance = new SpeechSynthesisUtterance(text); utterance.voice = selected; utterance.lang = locale;
    const version = speechGeneration.current;
    utterance.onend = () => { if (speechGeneration.current === version) { setPlaying(''); setBrowserPlaying(false); } };
    utterance.onerror = () => { if (speechGeneration.current === version) { setPlaying(''); setBrowserPlaying(false); setError('Browser speech playback failed.'); } };
    setBrowserPlaying(true); setPlaying(messageId); window.speechSynthesis.speak(utterance);
  };
  const play = async (messageId: string) => {
    if (playing === messageId && audio.current) {
      if (audio.current.paused) { try { await audio.current.play(); setPaused(false); } catch { setError('Tap play to start audio.'); } }
      else { audio.current.pause(); setPaused(true); }
      return;
    }
    cancel(); stopPlayback(); setError(''); setLoading(messageId);
    const version = generation.current;
    const controller = new AbortController(); abort.current = controller;
    try {
      const cacheKey = `${messageId}:${language}`;
      if (cachedMessage.current !== cacheKey) {
        clearAudio();
        setLoading(messageId);
        const res = await fetch('/api/v1/voice/synthesize/', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Session-Token': token }, signal: controller.signal,
          body: JSON.stringify({ conversation_id: conversationId, message_id: messageId, request_id: crypto.randomUUID(), language: language === 'auto' ? 'en-IN' : `${language}-IN` }) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Speech unavailable.');
        if (generation.current !== version) return;
        if (!Array.isArray(data.audio_chunks) || !data.audio_chunks.length) throw new Error('Speech response was empty.');
        urls.current = data.audio_chunks.map((part: string) => {
          const bytes = Uint8Array.from(atob(part), c => c.charCodeAt(0));
          return URL.createObjectURL(new Blob([bytes], { type: 'audio/mpeg' }));
        });
        cachedMessage.current = cacheKey;
      }
      chunkIndex.current = 0;
      const player = new Audio(urls.current[0]); audio.current = player;
      player.onended = () => {
        if (++chunkIndex.current >= urls.current.length) { stopPlayback(); return; }
        player.src = urls.current[chunkIndex.current];
        void player.play().catch(() => { stopPlayback(); setError('Playback was interrupted. Tap Speak to retry.'); });
      };
      await player.play(); setPlaying(messageId); setPaused(false);
    } catch (e) { if (generation.current === version) { stopPlayback(); setError(e instanceof Error ? e.message : 'Playback failed.'); } }
    finally { if (generation.current === version) { setLoading(''); abort.current = null; } }
  };
  const autoPlay = (messageId: string) => {
    if (!busy.current && !audio.current && !window.speechSynthesis?.speaking) void play(messageId);
  };
  return { enabled, fallbackAvailable, fallbackConsent, setFallbackConsent, state, error, clearError: () => setError(''), seconds, level, language, setLanguage, start, stop, cancel, play, autoPlay, stopPlayback, browserStart, browserStop, browserSpeak, browserPlaying, playing, paused, loading };
}
