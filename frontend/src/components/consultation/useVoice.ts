import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { DEFAULT_SEGMENT, DEFAULT_VAD, DictationSession, encodeWav, type FinishReason, type Segment, type SegmentOptions, type VadOptions } from './dictation';
import { appendFinal, begin, cancelValue, dedupeOverlap, setInterim, sync, type LiveDraft } from './liveDraft';
import { detectScriptLanguage, isIndianEnglish, languageName, recognitionLocale, resolveVoice } from './voiceOutput';
import { correctTranscript, replaceLast, type Correction, type CorrectionRule } from './speechCorrection';

type State = 'idle' | 'permission' | 'recording' | 'processing';
type Mode = 'live' | 'single' | 'browser' | 'recorder';
type RecognitionResult = ArrayLike<{ transcript: string }> & { isFinal?: boolean };
type Vocabulary = { corrections: CorrectionRule[]; phrases: { phrase: string; boost: number }[] };
export type SpeechFix = Correction & { applied: boolean };
type BrowserRecognition = {
  lang: string; interimResults: boolean; continuous: boolean;
  maxAlternatives?: number; phrases?: unknown;
  onresult: ((event: { resultIndex?: number; results: ArrayLike<RecognitionResult> }) => void) | null;
  onerror: ((event: { error?: string }) => void) | null; onend: (() => void) | null;
  start: () => void; stop: () => void; abort: () => void;
};
type SttQuota = { seconds_remaining: number; requests_remaining: number; minute_requests_remaining: number; min_seconds_per_request: number };
export type DraftAccess = { get: () => string; set: (value: string) => void };

const recognitionConstructor = () => {
  const browser = window as unknown as { SpeechRecognition?: new () => BrowserRecognition; webkitSpeechRecognition?: new () => BrowserRecognition };
  return browser.SpeechRecognition || browser.webkitSpeechRecognition;
};
/** Contextual biasing exists only in some browsers; without it recognition runs unchanged. */
function biasRecognition(instance: BrowserRecognition, phrases: Vocabulary['phrases']) {
  const Phrase = (window as unknown as { SpeechRecognitionPhrase?: new (phrase: string, boost: number) => unknown }).SpeechRecognitionPhrase;
  if (!Phrase || !('phrases' in instance) || !phrases.length) return false;
  try { instance.phrases = phrases.map(p => new Phrase(p.phrase, p.boost)); return true; } catch { return false; }
}
const languageKey = (token: string) => `caldim_voice_language:${token}`;
function readLanguage(token: string) {
  try { return (token && sessionStorage.getItem(languageKey(token))) || 'auto'; } catch { return 'auto'; }
}
const pcmCaptureSupported = () => typeof window.AudioContext === 'function' && typeof window.AudioContext.prototype?.createScriptProcessor === 'function';
const QUOTA_MESSAGE = 'Voice transcription limit reached for now. Recognised words are kept; please type the rest.';
const SESSION_MESSAGE = 'Your session has expired. Start a new session to use voice input.';

/** Live dictation needs room for a few segments; otherwise one complete-recording request. */
export function planTranscription(quota: SttQuota | null, live: boolean): 'live' | 'single' | null {
  if (!quota) return live ? 'live' : 'single';
  const min = quota.min_seconds_per_request || 10;
  const fits = (requests: number) => quota.seconds_remaining >= requests * min && quota.requests_remaining >= requests && quota.minute_requests_remaining >= requests;
  if (live && fits(4)) return 'live';
  return fits(1) ? 'single' : null;
}

const consentKey = (token: string) => `caldim_browser_speech_consent:${token}`;
function readConsent(token: string) {
  try { return Boolean(token) && sessionStorage.getItem(consentKey(token)) === '1'; } catch { return false; }
}

export function useVoice(token: string, conversationId: string, draft: DraftAccess) {
  const [enabled, setEnabled] = useState(false);
  const [serverTranscription, setServerTranscription] = useState(true);
  const [fallbackAvailable, setFallbackAvailable] = useState(false);
  // Server (Google Cloud) speech output; older backends omit the flag, meaning available.
  const [serverSpeech, setServerSpeech] = useState(true);
  // Browser speech consent is given "for this session": it survives a page refresh within the
  // same visitor session (sessionStorage) and never carries over to another session.
  const [fallbackConsent, setFallbackConsentState] = useState(() => readConsent(token));
  const setFallbackConsent = useCallback((on: boolean) => {
    setFallbackConsentState(on);
    try { if (token) sessionStorage.setItem(consentKey(token), on ? '1' : '0'); } catch { /* storage unavailable */ }
  }, [token]);
  const [browserLive, setBrowserLive] = useState(false);
  const [state, setState] = useState<State>('idle');
  const [mode, setMode] = useState<Mode | ''>('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);
  const [heard, setHeard] = useState(false);
  const [language, setLanguageState] = useState(() => readLanguage(token));
  const setLanguage = useCallback((code: string) => {
    setLanguageState(code);
    try { if (token) sessionStorage.setItem(languageKey(token), code); } catch { /* storage unavailable */ }
  }, [token]);
  const vocabulary = useRef<Vocabulary>({ corrections: [], phrases: [] });
  const phrasesRejected = useRef(false);
  const [fixes, setFixes] = useState<SpeechFix[]>([]);
  const [voiceNote, setVoiceNote] = useState('');
  const [languages, setLanguages] = useState<string[]>(['auto', 'en', 'ta', 'hi']);
  const [detectedLanguage, setDetectedLanguage] = useState('');
  const [playing, setPlaying] = useState('');
  const [browserPlaying, setBrowserPlaying] = useState(false);
  const [paused, setPaused] = useState(false);
  const [loading, setLoading] = useState('');
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [outputVoice, setOutputVoice] = useState('');
  const [voiceChoiceNeeded, setVoiceChoiceNeeded] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const recognition = useRef<BrowserRecognition | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const context = useRef<AudioContext | null>(null);
  const processor = useRef<ScriptProcessorNode | null>(null);
  const dictation = useRef<DictationSession | null>(null);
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
  const live = useRef(true);
  const vad = useRef<VadOptions>(DEFAULT_VAD);
  const segmentOptions = useRef<SegmentOptions>(DEFAULT_SEGMENT);
  const quota = useRef<SttQuota | null>(null);
  const liveDraft = useRef<LiveDraft | null>(null);
  const draftAccess = useRef(draft);
  useLayoutEffect(() => { draftAccess.current = draft; });

  useEffect(() => { setFallbackConsentState(readConsent(token)); setBrowserLive(false); setLanguageState(readLanguage(token)); }, [token]);
  useEffect(() => { if (!fallbackConsent) setBrowserLive(false); }, [fallbackConsent]);

  // Browser voices load asynchronously; keep the list current.
  useEffect(() => {
    if (!('speechSynthesis' in window)) return;
    const synth = window.speechSynthesis;
    const load = () => setVoices(synth.getVoices());
    load();
    synth.addEventListener?.('voiceschanged', load);
    return () => synth.removeEventListener?.('voiceschanged', load);
  }, []);

  // Draft writes: accept the user's own edits first, then apply the change.
  const writeDraft = useCallback((change: (d: LiveDraft) => LiveDraft) => {
    const current = liveDraft.current;
    if (!current) return;
    const next = change(sync(current, draftAccess.current.get()));
    liveDraft.current = next;
    draftAccess.current.set(next.applied);
  }, []);

  const stopPlayback = useCallback(() => {
    speechGeneration.current++;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    audio.current?.pause();
    if (audio.current) audio.current.onended = null;
    audio.current = null;
    chunkIndex.current = 0;
    setPlaying(''); setBrowserPlaying(false); setPaused(false); setLoading('');
  }, []);
  // Withdrawing browser-speech consent stops any browser speech at once.
  useEffect(() => { if (!fallbackConsent && 'speechSynthesis' in window && window.speechSynthesis.speaking) stopPlayback(); }, [fallbackConsent, stopPlayback]);
  const clearAudio = useCallback(() => {
    stopPlayback();
    urls.current.forEach(URL.revokeObjectURL);
    urls.current = [];
    cachedMessage.current = '';
  }, [stopPlayback]);
  const releaseCapture = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
    if (processor.current) { processor.current.onaudioprocess = null; processor.current.disconnect(); processor.current = null; }
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    void context.current?.close(); context.current = null;
    setLevel(0);
  }, []);
  /** Stops capture, recognition and every pending request. Leaves the input as it is. */
  const cancel = useCallback(() => {
    generation.current++;
    abort.current?.abort(); abort.current = null;
    if (recognition.current) { recognition.current.onend = null; recognition.current.abort(); recognition.current = null; }
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop();
    recorder.current = null;
    if (dictation.current) dictation.current.finished = true;
    dictation.current = null;
    busy.current = false;
    releaseCapture(); setState('idle'); setSeconds(0); setHeard(false); setMode('');
  }, [releaseCapture]);
  /** User Cancel: stop everything and put back the draft from before this recording. */
  const discard = useCallback(() => {
    const d = liveDraft.current;
    cancel();
    if (d) draftAccess.current.set(cancelValue(d, draftAccess.current.get()));
    liveDraft.current = null;
  }, [cancel]);

  useEffect(() => {
    const controller = new AbortController();
    fetch((import.meta.env.BASE_URL || '/') + 'api/v1/voice/config/', { headers: { 'X-Session-Token': token }, signal: controller.signal })
      .then(r => r.ok ? r.json() : Promise.reject()).then(config => {
        if (controller.signal.aborted) return;
        setEnabled(Boolean(config.enabled));
        setServerTranscription(config.server_transcription_available !== false);
        setFallbackAvailable(Boolean(config.browser_fallback_enabled));
        setServerSpeech(config.server_speech_available !== false);
        if (Array.isArray(config.languages)) setLanguages(config.languages);
        limit.current = config.max_seconds || 30;
        live.current = config.live_transcription !== false;
        quota.current = config.stt_quota || null;
        const v = config.vad || {};
        vad.current = { initialSilenceMs: v.initial_silence_ms ?? DEFAULT_VAD.initialSilenceMs, endSilenceMs: v.end_silence_ms ?? DEFAULT_VAD.endSilenceMs,
          pauseMs: v.pause_ms ?? DEFAULT_VAD.pauseMs, minRms: v.min_rms ?? DEFAULT_VAD.minRms, onsetMs: v.onset_ms ?? DEFAULT_VAD.onsetMs };
        const s = config.segment || {};
        segmentOptions.current = { minMs: (s.min_seconds ?? DEFAULT_SEGMENT.minMs / 1000) * 1000, maxMs: (s.max_seconds ?? DEFAULT_SEGMENT.maxMs / 1000) * 1000,
          overlapMs: s.overlap_ms ?? DEFAULT_SEGMENT.overlapMs };
      }).catch(() => { if (!controller.signal.aborted) setEnabled(false); });
    return () => { controller.abort(); cancel(); clearAudio(); liveDraft.current = null; };
  }, [token, conversationId, cancel, clearAudio]);

  // Published names and correction rules for this conversation. Local data; no AI request.
  const loadVocabulary = useCallback((signal?: AbortSignal) => {
    const query = new URLSearchParams({ language, ...(conversationId ? { conversation_id: conversationId } : {}) });
    void Promise.resolve(fetch(`${import.meta.env.BASE_URL || '/'}api/v1/voice/vocabulary/?${query}`, { headers: { 'X-Session-Token': token }, signal }))
      .then(r => (r?.ok ? r.json() : null)).then(data => {
        if (signal?.aborted || !Array.isArray(data?.corrections)) return;
        vocabulary.current = { corrections: data.corrections, phrases: Array.isArray(data.phrases) ? data.phrases : [] };
      }).catch(() => { /* recognition works without the vocabulary */ });
  }, [token, conversationId, language]);
  const voiceUsable = enabled || fallbackAvailable;
  useEffect(() => {
    vocabulary.current = { corrections: [], phrases: [] };
    setFixes([]);
    if (!voiceUsable) return;
    const controller = new AbortController();
    loadVocabulary(controller.signal);
    return () => controller.abort();
  }, [voiceUsable, loadVocabulary]);

  /** Correct newly finalised words only; existing input text is never rewritten. */
  const corrected = useCallback((text: string, heardAlternatives: string[] = []) => {
    const result = correctTranscript(text, vocabulary.current.corrections, heardAlternatives);
    const added = [...result.applied.map(f => ({ ...f, applied: true })), ...result.suggestions.map(f => ({ ...f, applied: false }))];
    if (added.length) setFixes(previous => [...previous, ...added].slice(-3));
    return result.text;
  }, []);
  /** Undo an applied correction, or accept a suggested one. Only the user triggers this. */
  const resolveFix = (index: number, accept: boolean) => {
    const fix = fixes[index];
    if (!fix) return;
    if (accept) {
      const [from, to] = fix.applied ? [fix.to, fix.from] : [fix.from, fix.to];
      const value = replaceLast(draftAccess.current.get(), from, to);
      draftAccess.current.set(value);
    }
    setFixes(previous => previous.filter((_, i) => i !== index));
  };

  const recognitionSupported = Boolean(typeof window !== 'undefined' && recognitionConstructor());
  const serverInput = enabled && serverTranscription;
  const useBrowser = fallbackAvailable && fallbackConsent && recognitionSupported && (browserLive || !serverInput);
  const inputAvailable = serverInput || useBrowser;

  // --- Browser live recognition (only with consent; audio goes to the browser's service).
  const browserStart = (retry = false) => {
    if (!fallbackAvailable || !fallbackConsent || (!retry && (busy.current || state !== 'idle'))) return;
    const Constructor = recognitionConstructor();
    if (!Constructor) { setError('This browser does not support live speech recognition. Use the microphone for server transcription.'); return; }
    abort.current?.abort(); abort.current = null; stopPlayback(); setError(''); setNotice('');
    const version = ++generation.current;
    const instance = new Constructor(); recognition.current = instance;
    // The browser recognises one configured language; it does not detect languages itself.
    instance.lang = recognitionLocale(language, navigator.language);
    instance.interimResults = true; instance.continuous = true; instance.maxAlternatives = 3;
    const biased = !phrasesRejected.current && biasRecognition(instance, vocabulary.current.phrases);
    if (!retry) { setFixes([]); loadVocabulary(); }
    liveDraft.current = begin(draftAccess.current.get());
    const finalised = new Set<number>();
    let stoppedByUser = false;
    instance.onresult = event => {
      if (version !== generation.current) return;
      let interim = '';
      for (let i = event.resultIndex ?? 0; i < event.results.length; i++) {
        const result = event.results[i]; const text = (result[0]?.transcript || '').trim();
        if (result.isFinal) {
          if (!finalised.has(i) && text) {
            finalised.add(i);
            const others = Array.from(result).slice(1).map(a => a?.transcript || '');
            const fixed = corrected(text, others);
            writeDraft(d => appendFinal(d, fixed));
          }
        } else interim = `${interim} ${text}`.trim();
      }
      writeDraft(d => setInterim(d, interim));
      setHeard(true);
    };
    instance.onerror = event => {
      if (version !== generation.current) return;
      const code = event?.error || '';
      if (code === 'aborted') return;
      if (code === 'phrases-not-supported' && biased) {
        // This recognizer rejects contextual phrases: start again without them.
        phrasesRejected.current = true;
        instance.onend = null; instance.abort(); recognition.current = null;
        if (timer.current) clearInterval(timer.current);
        timer.current = null;
        browserStart(true);
        return;
      }
      setError(code === 'not-allowed' || code === 'service-not-allowed' ? 'Microphone permission denied or browser speech services are blocked.'
        : code === 'no-speech' ? 'No speech detected.'
        : code === 'audio-capture' ? 'No microphone was found.'
        : code === 'language-not-supported' ? `Browser recognition does not support ${languageName(language)}. Choose another language or use server transcription.`
        : code === 'network' ? 'The browser speech service could not be reached. Turn off instant browser recognition to use server transcription.'
        : 'Browser speech recognition stopped unexpectedly.');
    };
    instance.onend = () => {
      if (version !== generation.current) return;
      // Keep words that were still unconfirmed when recognition ended (user can edit them).
      const d = liveDraft.current;
      if (d?.interim) { const fixed = corrected(d.interim); writeDraft(x => appendFinal(x, fixed)); }
      if (!stoppedByUser && !finalised.size && !d?.interim) setError(prev => prev || 'No speech detected.');
      if (timer.current) clearInterval(timer.current);
      timer.current = null; recognition.current = null; busy.current = false; setState('idle'); setMode(''); setSeconds(0);
    };
    (instance as BrowserRecognition & { stopByUser?: () => void }).stopByUser = () => { stoppedByUser = true; instance.stop(); };
    try {
      busy.current = true; setMode('browser'); setState('recording'); setSeconds(0); setHeard(false); instance.start();
      const started = Date.now();
      timer.current = setInterval(() => {
        const elapsed = (Date.now() - started) / 1000; setSeconds(Math.floor(elapsed));
        if (elapsed >= limit.current) instance.stop();
      }, 250);
    } catch {
      busy.current = false; recognition.current = null; setState('idle'); setMode(''); setError('Browser speech recognition could not start.');
    }
  };
  const browserStop = () => {
    const r = recognition.current as (BrowserRecognition & { stopByUser?: () => void }) | null;
    if (r?.stopByUser) r.stopByUser(); else r?.stop();
  };

  // --- Server transcription (Groq) of one WAV/recording.
  const transcribeAudio = async (blob: Blob, name: string, version: number, extra: Record<string, string>) => {
    const form = new FormData();
    form.append('audio', blob, name);
    form.append('conversation_id', conversationId); form.append('request_id', crypto.randomUUID());
    form.append('language', language);
    Object.entries(extra).forEach(([k, v]) => form.append(k, v));
    const controller = abort.current || new AbortController(); abort.current = controller;
    const res = await fetch((import.meta.env.BASE_URL || '/') + 'api/v1/voice/transcribe/', { method: 'POST', headers: { 'X-Session-Token': token }, body: form, signal: controller.signal });
    const data = await res.json().catch(() => ({}));
    if (version === generation.current && data.stt_quota) quota.current = data.stt_quota;
    return { status: res.status, ok: res.ok, data };
  };

  const start = async () => {
    if (!inputAvailable || state !== 'idle' || busy.current) return;
    if (useBrowser) { browserStart(); return; }
    const pcm = pcmCaptureSupported();
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || (!pcm && !window.MediaRecorder)) {
      setError('Microphone recording requires a secure origin and a supported browser.'); return;
    }
    const plan = planTranscription(quota.current, live.current);
    if (!plan) { setError(QUOTA_MESSAGE); return; }
    busy.current = true; abort.current?.abort(); abort.current = null; stopPlayback(); setError(''); setNotice(''); setState('permission');
    const version = ++generation.current;
    setFixes([]); loadVocabulary();
    let media: MediaStream;
    try {
      media = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      if (version === generation.current) {
        const name = (e as { name?: string })?.name;
        busy.current = false; releaseCapture(); setState('idle');
        setError(name === 'NotFoundError' || name === 'OverconstrainedError' ? 'No microphone was found.' : 'Microphone permission denied or device unavailable.');
      }
      return;
    }
    if (version !== generation.current) { media.getTracks().forEach(t => t.stop()); return; }
    stream.current = media;
    liveDraft.current = begin(draftAccess.current.get());
    if (!pcm) { recordWhole(media, version); return; }

    // PCM capture: voice activity detection, automatic stop and (live mode) segments.
    const ctx = new AudioContext(); context.current = ctx;
    const node = ctx.createScriptProcessor(4096, 1, 1); processor.current = node;
    const mute = ctx.createGain(); mute.gain.value = 0;
    ctx.createMediaStreamSource(media).connect(node); node.connect(mute); mute.connect(ctx.destination);
    const recordingId = crypto.randomUUID();
    let queue = Promise.resolve();
    let lastText = '';
    let stopSending = false;
    let fallbackFrom: number | null = null;   // first sample not transcribed live, after a failure
    const session = new DictationSession({
      sampleRate: ctx.sampleRate, live: plan === 'live', vad: vad.current, segment: segmentOptions.current, maxMs: limit.current * 1000 - 500,
      onSegment: segment => { queue = queue.then(() => sendSegment(segment)); },
      onFinish: (reason, heardSpeech) => finishCapture(reason, heardSpeech),
    });
    dictation.current = session;

    const sendSegment = async (segment: Segment) => {
      if (version !== generation.current || stopSending) return;
      if (fallbackFrom !== null && !segment.final) return;          // wait and send the rest once
      if (fallbackFrom === null && !segment.voiced) return;         // nothing spoken: never sent
      const samples = fallbackFrom !== null ? session.audioFrom(fallbackFrom) : segment.samples;
      try {
        const { status, ok, data } = await transcribeAudio(encodeWav(samples, ctx.sampleRate), 'segment.wav', version,
          { recording_id: recordingId, segment_index: String(segment.index), ...(lastText ? { previous_text: lastText.slice(-200) } : {}) });
        if (version !== generation.current) return;
        if (ok) {
          const text = dedupeOverlap(lastText, String(data.transcript || ''), segment.overlap ? 1 : 2);
          // Overlap removal compares what the provider heard; correction applies to what is shown.
          if (text) { const fixed = corrected(text); writeDraft(d => appendFinal(d, fixed)); lastText = `${lastText} ${text}`.trim(); }
          if (data.language) setDetectedLanguage(String(data.language));
          if (fallbackFrom !== null) setNotice('');
          return;
        }
        if (status === 422) return;                                   // no speech in this part
        if (status === 429 || status === 401) {
          stopSending = true; setError(status === 429 ? QUOTA_MESSAGE : SESSION_MESSAGE);
          session.finish(status === 429 ? 'quota' : 'session'); return;
        }
        if (status === 400 || status === 403 || status === 409 || segment.final || fallbackFrom !== null) {
          setError(data.error || 'Transcription failed. Your text is kept; try again or type.'); return;
        }
        fallbackFrom = segment.startSample;
        setNotice('Live transcription paused. The rest is transcribed when you stop.');
      } catch (e) {
        if (version !== generation.current || (e as { name?: string })?.name === 'AbortError') return;
        if (segment.final || fallbackFrom !== null) { setError('Transcription failed (network). Your text is kept; try again or type.'); return; }
        fallbackFrom = segment.startSample;
        setNotice('Live transcription paused. The rest is transcribed when you stop.');
      }
    };

    const finishCapture = (reason: FinishReason, heardSpeech: boolean) => {
      if (version !== generation.current) return;
      releaseCapture();
      dictation.current = null;
      if (!heardSpeech && reason !== 'quota' && reason !== 'session') setError('No speech detected. Nothing was sent.');
      setState('processing');
      void queue.then(() => {
        if (version !== generation.current) return;
        busy.current = false; abort.current = null; setState('idle'); setMode(''); setSeconds(0); setHeard(false);
      });
    };

    node.onaudioprocess = event => {
      if (version !== generation.current || session.finished) return;
      session.push(new Float32Array(event.inputBuffer.getChannelData(0)));
    };
    setMode(plan); setState('recording'); setSeconds(0); setHeard(false); setDetectedLanguage('');
    const started = Date.now();
    timer.current = setInterval(() => {
      if (version !== generation.current) return;
      setSeconds(Math.floor((Date.now() - started) / 1000));
      setLevel(Math.min(1, session.level * 5));
      setHeard(session.vad.heard);
    }, 100);
  };

  // Complete-recording fallback for browsers without PCM capture (MediaRecorder upload).
  const recordWhole = (media: MediaStream, version: number) => {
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
      try {
        const { ok, status, data } = await transcribeAudio(new Blob(chunks, { type: instance.mimeType }), 'recording', version, {});
        if (version !== generation.current) return;
        if (ok) {
          const fixed = corrected(String(data.transcript || ''));
          writeDraft(d => appendFinal(d, fixed));
          if (data.language) setDetectedLanguage(String(data.language));
        } else setError(status === 429 ? QUOTA_MESSAGE : status === 401 ? SESSION_MESSAGE : data.error || 'Transcription failed.');
      } catch (e) { if (version === generation.current && (e as { name?: string })?.name !== 'AbortError') setError(e instanceof Error ? e.message : 'Transcription failed.'); }
      finally { if (version === generation.current) { busy.current = false; setState('idle'); setMode(''); abort.current = null; } }
    };
    instance.start(); setMode('recorder'); setState('recording'); setSeconds(0);
    const started = Date.now();
    timer.current = setInterval(() => {
      analyser.getByteTimeDomainData(samples);
      const level = Math.sqrt(samples.reduce((sum, n) => sum + ((n - 128) / 128) ** 2, 0) / samples.length);
      setLevel(Math.min(1, level * 5));
      const elapsed = (Date.now() - started) / 1000; setSeconds(Math.floor(elapsed));
      if (elapsed >= Math.max(1, limit.current - 0.5) && instance.state === 'recording') instance.stop();
    }, 100);
  };

  const stop = () => {
    if (recognition.current) browserStop();
    else if (dictation.current) dictation.current.finish('manual');
    else if (recorder.current?.state === 'recording') recorder.current.stop();
  };

  // --- Speech output.
  const browserSpeak = (messageId: string, markdown: string) => {
    if (!fallbackAvailable || !fallbackConsent || !('speechSynthesis' in window)) { setError('Browser speech is not enabled or supported.'); return; }
    const text = markdown.replace(/```[\s\S]*?```/g, ' ').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/https?:\/\/\S+/g, ' ').replace(/[#*_`>|~]/g, ' ').replace(/[ \t]+/g, ' ').replace(/ *\n */g, '\n').trim();
    if (!text) { setError('There is no readable text to speak.'); return; }
    // The reply's own script decides the voice; the speech-input language is only an input preference.
    const code = detectScriptLanguage(text);
    const available = voices.length ? voices : window.speechSynthesis.getVoices();
    const { voice, match } = resolveVoice(available, `${code}-IN`, outputVoice);
    setVoiceNote(voice && code === 'en' && match === 'language' && !isIndianEnglish(voice.lang)
      ? `No Indian English voice is available on this device. Reading with ${voice.name} (${voice.lang}).` : '');
    if (!voice) {
      setVoiceChoiceNeeded(true);
      setError(`No ${languageName(code)} voice is installed in this browser. Choose an available voice in Voice options, or add one in your device's speech settings.`);
      return;
    }
    cancel(); stopPlayback(); setVoiceChoiceNeeded(false);
    const utterance = new SpeechSynthesisUtterance(text); utterance.voice = voice; utterance.lang = voice.lang;
    const version = speechGeneration.current;
    utterance.onend = () => { if (speechGeneration.current === version) { setPlaying(''); setBrowserPlaying(false); } };
    utterance.onerror = () => { if (speechGeneration.current === version) { setPlaying(''); setBrowserPlaying(false); setError('Browser speech playback failed.'); } };
    setBrowserPlaying(true); setPlaying(messageId); window.speechSynthesis.speak(utterance);
  };
  /** Speaks arbitrary text (e.g. the closing message) with consented browser speech; resolves when done or after timeoutMs. */
  const speakText = (text: string, timeoutMs = 9000): Promise<boolean> => new Promise(resolve => {
    if (!fallbackAvailable || !fallbackConsent || !('speechSynthesis' in window) || !text.trim()) { resolve(false); return; }
    const code = detectScriptLanguage(text);
    const available = voices.length ? voices : window.speechSynthesis.getVoices();
    const { voice } = resolveVoice(available, `${code}-IN`, outputVoice);
    if (!voice) { resolve(false); return; }
    cancel(); stopPlayback();
    const utterance = new SpeechSynthesisUtterance(text); utterance.voice = voice; utterance.lang = voice.lang;
    const version = speechGeneration.current;
    let settled = false;
    const done = (spoken: boolean) => { if (settled) return; settled = true; clearTimeout(guard); if (speechGeneration.current === version) { setPlaying(''); setBrowserPlaying(false); } resolve(spoken); };
    const guard = setTimeout(() => done(false), timeoutMs);
    utterance.onend = () => done(true); utterance.onerror = () => done(false);
    setBrowserPlaying(true); setPlaying('closing'); window.speechSynthesis.speak(utterance);
  });
  const pausePlayback = () => {
    if (browserPlaying && 'speechSynthesis' in window) { window.speechSynthesis.pause(); setPaused(true); }
    else if (audio.current && !audio.current.paused) { audio.current.pause(); setPaused(true); }
  };
  const resumePlayback = () => {
    if (browserPlaying && 'speechSynthesis' in window) { window.speechSynthesis.resume(); setPaused(false); }
    else if (audio.current?.paused) void audio.current.play().then(() => setPaused(false)).catch(() => setError('Tap play to start audio.'));
  };
  /** variant 'summary' speaks the server-composed narration when the message has one; 'full' the whole answer. */
  const play = async (messageId: string, content = '', variant: 'summary' | 'full' = 'summary') => {
    if (playing === messageId && audio.current && cachedMessage.current?.endsWith(`:${variant}`)) {
      if (audio.current.paused) { try { await audio.current.play(); setPaused(false); } catch { setError('Tap play to start audio.'); } }
      else { audio.current.pause(); setPaused(true); }
      return;
    }
    cancel(); stopPlayback(); setError(''); setVoiceNote(''); setLoading(messageId);
    const version = generation.current;
    const controller = new AbortController(); abort.current = controller;
    // Speak the reply in the language of its own script (English for Latin text), whatever
    // language was chosen for speech input.
    const speechLanguage = `${detectScriptLanguage(content)}-IN`;
    try {
      const cacheKey = `${messageId}:${speechLanguage}:${variant}`;
      if (cachedMessage.current !== cacheKey) {
        clearAudio();
        setLoading(messageId);
        const res = await fetch((import.meta.env.BASE_URL || '/') + 'api/v1/voice/synthesize/', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Session-Token': token }, signal: controller.signal,
          body: JSON.stringify({ conversation_id: conversationId, message_id: messageId, request_id: crypto.randomUUID(), language: speechLanguage, variant }) });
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
  const autoPlay = (messageId: string, content = '') => {
    if (!serverSpeech) return;
    if (!busy.current && !audio.current && !window.speechSynthesis?.speaking) void play(messageId, content);
  };
  return {
    enabled, inputAvailable, serverTranscription, serverSpeech, fallbackAvailable, fallbackConsent, setFallbackConsent,
    recognitionSupported, browserLive, setBrowserLive, usingBrowserRecognition: useBrowser,
    state, mode, error, notice, clearError: () => { setError(''); setNotice(''); }, seconds, level, heard,
    language, setLanguage, languages, detectedLanguage,
    start, stop, cancel, discard, play, autoPlay, stopPlayback, pausePlayback, resumePlayback, speakText,
    browserStart: () => browserStart(), browserStop, browserSpeak, browserPlaying, playing, paused, loading,
    voices, outputVoice, setOutputVoice, voiceChoiceNeeded, voiceNote, fixes, resolveFix,
  };
}
