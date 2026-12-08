import { useEffect, useRef, useState } from 'react';
import { Mic, Square, X } from 'lucide-react';
import type { useVoice } from './useVoice';
import { isIndianEnglish, languageName, preferenceName, recognitionLocale } from './voiceOutput';

type Voice = ReturnType<typeof useVoice>;
const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

/** Recording / finishing strip shown above the chat input while dictating. */
export function VoiceRecordingBar({ voice }: { voice: Voice }) {
  const [bars, setBars] = useState<number[]>([0, 0, 0, 0, 0, 0, 0]);
  useEffect(() => { setBars(previous => [...previous.slice(1), voice.level]); }, [voice.level]);
  if (voice.state === 'idle') return null;
  const recording = voice.state === 'recording';
  const label = voice.state === 'permission' ? 'Waiting for microphone permission…'
    : voice.state === 'processing' ? 'Finishing transcription…'
    : voice.notice || (voice.mode === 'browser' ? 'Listening (browser recognition)…' : voice.heard ? 'Listening…' : 'Listening — start speaking');
  return (
    <div className="flex items-center gap-3 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F9F7] text-xs text-[#3F4944]" aria-label="Voice recording">
      {recording && <span className="w-2 h-2 rounded-full bg-[#C2410C] animate-pulse shrink-0" aria-hidden="true" />}
      {recording && <span role="status" aria-label="Recording time" className="tabular-nums font-semibold text-[#191D1B]">{clock(voice.seconds)}</span>}
      {recording && voice.mode !== 'browser' && (
        <span aria-label="Microphone audio level" className="flex items-end gap-0.5 h-4 shrink-0">
          {bars.map((value, i) => <span key={i} className="w-1 rounded-sm bg-[#126D65]" style={{ height: `${Math.max(12, Math.min(100, value * 100))}%` }} />)}
        </span>
      )}
      <span className="truncate flex-1 text-[#5E6763]" aria-live="polite">{label}</span>
      <button type="button" onClick={voice.discard} className="px-2 py-1 rounded-md text-[#B43C3C] hover:bg-[#FDF0F0] font-semibold cursor-pointer">Cancel</button>
    </div>
  );
}

/** What the recognizer corrected (with Undo) or might have misheard (with Use), plus voice notes. */
export function VoiceFixes({ voice, draft }: { voice: Voice; draft: string }) {
  // A notice only matters while its word is still in the input (it goes away once sent or deleted).
  const shown = (voice.fixes ?? []).map((fix, i) => ({ fix, i })).filter(({ fix }) => draft.includes(fix.applied ? fix.to : fix.from));
  if (!shown.length && !voice.voiceNote) return null;
  return (
    <div className="flex flex-col gap-1 text-xs text-[#3F4944]" aria-live="polite">
      {shown.map(({ fix, i }) => (
        <div key={`${fix.from}-${fix.to}-${i}`} className="flex flex-wrap items-center gap-2 px-3 py-1 rounded-lg border border-[#DDE2DE] bg-[#F7F9F7]">
          <span className="flex-1">{fix.applied ? <>Heard “{fix.from}”, written as “{fix.to}”.</> : <>Did you mean “{fix.to}” instead of “{fix.from}”?</>}</span>
          <button type="button" onClick={() => voice.resolveFix(i, true)} className="font-semibold text-[#126D65] underline cursor-pointer">{fix.applied ? 'Undo' : `Use ${fix.to}`}</button>
          <button type="button" onClick={() => voice.resolveFix(i, false)} aria-label="Dismiss" className="text-[#68716D] cursor-pointer"><X className="w-3 h-3" /></button>
        </div>
      ))}
      {voice.voiceNote && <p className="px-3 text-[11px] text-[#68716D]">{voice.voiceNote}</p>}
    </div>
  );
}

export type AutoSpeakControl = { enabled: boolean; enable: () => boolean; disable: () => void; needsBrowserConsent: boolean; shouldOffer: boolean };
type OptionsProps = { voice: Voice; autoSpeak: AutoSpeakControl };

const AUTO_SPEAK_LABEL = 'Automatically speak responses';
const BROWSER_NOTE = 'Uses your browser speech service; reply text may be sent to your browser provider.';

/** Offered once per session at the first interaction; nothing plays until the visitor turns it on. */
export function AutoSpeakOffer({ autoSpeak }: { autoSpeak: AutoSpeakControl }) {
  if (!autoSpeak.shouldOffer) return null;
  return (
    <div role="region" aria-label="Automatic speech offer" className="mx-auto mb-2 max-w-3xl flex flex-wrap items-center gap-2 rounded-xl border border-[#CFE3D8] bg-[#F1F8F4] px-3 py-2 text-xs text-[#24302B]">
      <span className="font-semibold">{AUTO_SPEAK_LABEL}?</span>
      <span className="text-[#56625C]">Replies will be read aloud as they arrive.{autoSpeak.needsBrowserConsent ? ` ${BROWSER_NOTE}` : ''}</span>
      <span className="ml-auto flex gap-2">
        <button type="button" onClick={() => autoSpeak.enable()} className="px-3 py-1.5 rounded-lg bg-[#0B5546] text-white font-semibold cursor-pointer">Turn on</button>
        <button type="button" onClick={() => autoSpeak.disable()} className="px-3 py-1.5 rounded-lg border border-[#CFD8D3] bg-white font-semibold cursor-pointer">Not now</button>
      </span>
    </div>
  );
}

/** Minimal language indicator that opens voice preferences, consent and provider notices. */
export function VoiceOptions({ voice, autoSpeak }: OptionsProps) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', close); document.addEventListener('keydown', close);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close); };
  }, [open]);
  useEffect(() => { if (voice.voiceChoiceNeeded) setOpen(true); }, [voice.voiceChoiceNeeded]);
  if (!voice.inputAvailable && !voice.fallbackAvailable && !voice.enabled) return null;
  const chip = voice.language === 'auto'
    ? (voice.detectedLanguage ? `Auto · ${languageName(voice.detectedLanguage)}` : 'Auto')
    : preferenceName(voice.language);
  return (
    <div className="relative shrink-0" ref={box}>
      <button type="button" onClick={() => setOpen(o => !o)} aria-label="Voice options" aria-expanded={open} title="Voice language and options"
        className="h-8 px-2 rounded-md text-[11px] font-semibold text-[#545E59] hover:bg-[#EAF2EC] cursor-pointer whitespace-nowrap">
        {chip}
      </button>
      {open && (
        <div role="dialog" aria-label="Voice options panel" className="fixed inset-x-3 bottom-24 sm:absolute sm:inset-x-auto sm:bottom-10 sm:right-0 sm:w-80 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-3 space-y-2.5 z-50 text-xs text-[#3F4944]">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-[#191D1B]">Voice options</span>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close voice options" className="w-6 h-6 rounded flex items-center justify-center hover:bg-[#F3F6F3] cursor-pointer"><X className="w-3.5 h-3.5" /></button>
          </div>
          <label className="flex items-center justify-between gap-2">
            <span>Speech language</span>
            <select aria-label="Voice language" value={voice.language} onChange={e => voice.setLanguage(e.target.value)} disabled={voice.state !== 'idle'} className="border border-[#DDE2DE] rounded px-1.5 py-1 bg-white">
              {voice.languages.map(code => <option key={code} value={code}>{preferenceName(code)}</option>)}
            </select>
          </label>
          <p className="text-[11px] text-[#68716D]">Auto lets the transcription service detect the spoken language. Speech stays in the language spoken; nothing is translated.</p>
          {voice.enabled && <p className="text-[11px] text-[#68716D]">Voice recordings are sent to Groq for transcription; {voice.serverSpeech ? 'spoken replies use Google Cloud.' : 'server speech for replies is not available.'} Avoid confidential details in shared spaces.</p>}
          {voice.enabled && (voice.serverSpeech || voice.fallbackAvailable) && (
            <label className="flex items-start gap-2">
              <input type="checkbox" className="mt-0.5" checked={autoSpeak.enabled} onChange={e => { if (e.target.checked) autoSpeak.enable(); else autoSpeak.disable(); }} />
              <span>{AUTO_SPEAK_LABEL}{autoSpeak.needsBrowserConsent ? <span className="block text-[11px] text-[#68716D]">{BROWSER_NOTE}</span> : null}</span>
            </label>
          )}
          {voice.fallbackAvailable && <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5" checked={voice.fallbackConsent} onChange={e => { voice.cancel(); voice.stopPlayback(); voice.setFallbackConsent(e.target.checked); }} />Allow browser speech services for this session; audio may be sent to your browser provider.</label>}
          {voice.fallbackAvailable && voice.fallbackConsent && (
            voice.recognitionSupported ? (
              <label className="flex items-start gap-2">
                <input type="checkbox" className="mt-0.5" checked={voice.browserLive || !voice.serverTranscription || !voice.enabled} disabled={!voice.enabled || !voice.serverTranscription || voice.state !== 'idle'}
                  onChange={e => voice.setBrowserLive(e.target.checked)} />
                <span>Instant browser recognition (words appear as you speak). {voice.language === 'auto' ? `Uses ${recognitionLocale('auto', navigator.language)}; it does not detect languages automatically.` : ''}</span>
              </label>
            ) : <p className="text-[11px] text-[#68716D]">Instant browser recognition is not supported in this browser; server transcription is used.</p>
          )}
          {voice.fallbackAvailable && voice.fallbackConsent && voice.voices.length > 0 && (
            <label className="flex items-center justify-between gap-2">
              <span>Browser reply voice</span>
              <select aria-label="Browser reply voice" value={voice.outputVoice} onChange={e => voice.setOutputVoice(e.target.value)} className="max-w-[11rem] border border-[#DDE2DE] rounded px-1.5 py-1 bg-white">
                <option value="">Automatic</option>
                {voice.voices.map(v => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}
              </select>
            </label>
          )}
          {voice.fallbackAvailable && voice.fallbackConsent && voice.voices.length > 0 && !voice.voices.some(v => isIndianEnglish(v.lang)) && (
            <p className="text-[11px] text-[#68716D]">No Indian English voice is installed on this device; another English voice is used.</p>
          )}
        </div>
      )}
    </div>
  );
}

/** Microphone button; becomes Stop while recording. */
export function MicButton({ voice }: { voice: Voice }) {
  const recording = voice.state === 'recording';
  return (
    <button
      type="button"
      onClick={recording ? voice.stop : voice.start}
      disabled={!voice.inputAvailable || (voice.state !== 'idle' && !recording)}
      aria-label={recording ? 'Stop recording' : 'Voice input'}
      title={recording ? 'Stop recording' : voice.inputAvailable ? 'Voice input' : 'Voice input unavailable'}
      className={`w-11 h-11 rounded-lg flex items-center justify-center transition-colors cursor-pointer shrink-0 disabled:opacity-40 disabled:cursor-not-allowed ${recording ? 'bg-[#FDF0F0] text-[#B43C3C] hover:bg-[#FBE3E3]' : 'text-[#545E59] hover:bg-[#EAF2EC]'}`}
    >
      {recording ? <Square className="w-3.5 h-3.5 fill-current" /> : <Mic className="w-4 h-4" />}
    </button>
  );
}
