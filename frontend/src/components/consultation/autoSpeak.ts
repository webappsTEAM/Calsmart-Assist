// Session-level "Automatically speak responses".
//
// Speaks each completed, eligible assistant message once, keyed by its
// authoritative message id. Messages already present when a conversation is
// loaded (history, refresh) are a baseline and are never spoken; only a fresh
// product introduction may be allowed explicitly. Turning the setting on is a
// user gesture, so browser autoplay rules are respected, and browser speech is
// used only with the visitor's consent.
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ConversationMessage } from '../../types';

export interface AutoSpeakVoice {
  enabled: boolean;
  serverSpeech: boolean;
  fallbackAvailable: boolean;
  fallbackConsent: boolean;
  setFallbackConsent: (on: boolean) => void;
  state: string;
  play: (messageId: string, content?: string) => Promise<void> | void;
  browserSpeak: (messageId: string, content: string) => void;
  stopPlayback: () => void;
  speakText: (text: string, timeoutMs?: number) => Promise<boolean>;
}

type Stored = 'on' | 'off' | '';
const storageKey = (token: string) => `caldim_autospeak:${token}`;

function readStored(token: string): Stored {
  if (!token) return '';
  try { return (sessionStorage.getItem(storageKey(token)) as Stored) || ''; } catch { return ''; }
}

function writeStored(token: string, value: Stored) {
  if (!token) return;
  try { sessionStorage.setItem(storageKey(token), value); } catch { /* storage unavailable */ }
}

const TRANSIENT_ID = /^(initial-|temp-|local-|pending-|optimistic-)/;

/** Completed assistant output that may be spoken: never loading, failed, cancelled or local placeholders. */
export function isSpeakable(m: ConversationMessage): boolean {
  if (!m || m.role !== 'assistant' || !m.id || TRANSIENT_ID.test(m.id)) return false;
  if (m.is_error || m.is_fallback || m.metadata?.is_error) return false;
  if (m.queue_status && m.queue_status !== 'completed') return false;
  return Boolean((m.content || '').trim());
}

/** Whether speech output can work for this session at all (the production voice flag gates it). */
export function speechOutputPossible(voice: Pick<AutoSpeakVoice, 'enabled' | 'serverSpeech' | 'fallbackAvailable'>) {
  return voice.enabled && (voice.serverSpeech || voice.fallbackAvailable);
}

export function useAutoSpeak(token: string, conversationId: string, messages: ConversationMessage[], voice: AutoSpeakVoice) {
  const [enabled, setEnabled] = useState(() => readStored(token) === 'on');
  const [decided, setDecided] = useState(() => readStored(token) !== '');
  // Per conversation: ids that must never be spoken again (spoken or baseline).
  const seen = useRef(new Map<string, Set<string>>());
  const allowed = useRef(new Set<string>());
  // The conversation whose freshly loaded messages are on screen; '' while switching.
  const loaded = useRef('');
  const voiceRef = useRef(voice);
  voiceRef.current = voice;

  useEffect(() => {
    const stored = readStored(token);
    setEnabled(stored === 'on');
    setDecided(stored !== '');
    seen.current = new Map();
    allowed.current = new Set();
  }, [token]);

  // Browser speech needs consent; withdrawing it while the server cannot speak turns the setting off.
  useEffect(() => {
    if (enabled && !voice.serverSpeech && !voice.fallbackConsent) {
      setEnabled(false);
      writeStored(token, 'off');
    }
  }, [enabled, voice.serverSpeech, voice.fallbackConsent, token]);

  useEffect(() => { loaded.current = ''; }, [conversationId]);

  /** Marks a loaded conversation's current messages as history. */
  const baseline = useCallback((convId: string, list: ConversationMessage[]) => {
    const ids = seen.current.get(convId) || new Set<string>();
    for (const m of list) if (m?.id && !allowed.current.has(m.id)) ids.add(m.id);
    seen.current.set(convId, ids);
    loaded.current = convId;
  }, []);

  /** Allows one specific new message (a fresh product introduction) to be spoken once. */
  const allowOnce = useCallback((messageId: string) => { if (messageId) allowed.current.add(messageId); }, []);

  const speak = useCallback((m: ConversationMessage) => {
    const v = voiceRef.current;
    // Spoken narration is the concise summary the server composed (no extra model call); the full answer stays on screen.
    const text = (m.speech_text || '').trim() || m.content;
    if (v.serverSpeech) void v.play(m.id, text);
    else if (v.fallbackAvailable && v.fallbackConsent) v.browserSpeak(m.id, text);
  }, []);

  useEffect(() => {
    const ids = seen.current.get(conversationId);
    if (!ids || loaded.current !== conversationId) return;   // not loaded yet: nothing is new
    const fresh = messages.filter(m => m?.id && !ids.has(m.id) && isSpeakable(m));
    if (!fresh.length) return;
    for (const m of fresh) { ids.add(m.id); allowed.current.delete(m.id); }
    // Never interrupt the microphone, and never overlap: only the latest reply is spoken.
    if (!enabled || voiceRef.current.state !== 'idle') return;
    speak(fresh[fresh.length - 1]);
  }, [messages, conversationId, enabled, speak]);

  const enable = useCallback(() => {
    const v = voiceRef.current;
    if (!speechOutputPossible(v)) return false;
    if (!v.serverSpeech) v.setFallbackConsent(true); // the visitor's explicit choice is the consent
    setEnabled(true); setDecided(true); writeStored(token, 'on');
    return true;
  }, [token]);

  const disable = useCallback(() => {
    setEnabled(false); setDecided(true); writeStored(token, 'off');
    voiceRef.current.stopPlayback();
  }, [token]);

  /** Speaks the closing message once with consented browser speech; bounded so closure is never held up. */
  const speakClosing = useCallback(async (text: string, timeoutMs = 9000) => {
    const v = voiceRef.current;
    if (!enabled || !text || !v.fallbackAvailable || !v.fallbackConsent) return false;
    return v.speakText(text, timeoutMs);
  }, [enabled]);

  return {
    enabled, decided, enable, disable, baseline, allowOnce, speakClosing,
    shouldOffer: !decided && speechOutputPossible(voice),
    needsBrowserConsent: !voice.serverSpeech,
  };
}
