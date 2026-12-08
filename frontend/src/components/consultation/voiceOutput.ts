// Language helpers and browser speech-synthesis voice resolution.

export const LANGUAGE_NAMES: Record<string, string> = {
  auto: 'Auto', en: 'English', ta: 'Tamil', hi: 'Hindi', te: 'Telugu', kn: 'Kannada', ml: 'Malayalam',
  mr: 'Marathi', bn: 'Bengali', gu: 'Gujarati', pa: 'Punjabi', ur: 'Urdu',
};
export const languageName = (code?: string | null) => (code ? LANGUAGE_NAMES[code] || code : '');

const SCRIPTS: [RegExp, string][] = [
  [/[஀-௿]/g, 'ta'], [/[ऀ-ॿ]/g, 'hi'], [/[ఀ-౿]/g, 'te'],
  [/[ಀ-೿]/g, 'kn'], [/[ഀ-ൿ]/g, 'ml'],
];

/** Language of a reply by its writing system (Latin text, or no Indic script, is English). */
export function detectScriptLanguage(text: string): string {
  let best = 'en'; let count = 0;
  for (const [pattern, code] of SCRIPTS) {
    const n = text.match(pattern)?.length ?? 0;
    if (n > count) { best = code; count = n; }
  }
  return best;
}

/** Label in the language preference list: English recognition is tuned to Indian English. */
export const preferenceName = (code: string) => (code === 'en' ? 'English — India' : code === 'auto' ? 'Auto detect' : languageName(code));

/**
 * Locale for browser recognition, which takes exactly one language and cannot detect it.
 * With Auto, an English browser is set to Indian English; other browser languages are kept.
 */
export function recognitionLocale(preference: string, browserLanguage: string): string {
  if (preference !== 'auto') return `${preference}-IN`;
  return !browserLanguage || /^en\b/i.test(browserLanguage) ? 'en-IN' : browserLanguage;
}

export const isIndianEnglish = (lang: string) => lang.replace('_', '-').toLowerCase() === 'en-in';

type VoiceLike = Pick<SpeechSynthesisVoice, 'voiceURI' | 'name' | 'lang' | 'default' | 'localService'>;
export type VoiceMatch<V extends VoiceLike> = { voice: V | null; match: 'user' | 'exact' | 'language' | null };

const norm = (lang: string) => lang.replace('_', '-').toLowerCase();
const base = (lang: string) => norm(lang).split('-')[0];

/**
 * Picks a browser voice for a locale, in this order: an exact locale match, another voice of
 * the same language (the device default first, e.g. en-GB or en-US for en-IN), then the
 * user's chosen voice. A chosen voice of the reply's own language is preferred over the
 * automatic match. Returns null rather than reading a language with an unrelated voice the
 * user did not choose.
 */
export function resolveVoice<V extends VoiceLike>(voices: V[], locale: string, preferredURI = ''): VoiceMatch<V> {
  const chosen = preferredURI ? voices.find(v => v.voiceURI === preferredURI) : undefined;
  if (chosen && base(chosen.lang) === base(locale)) return { voice: chosen, match: 'user' };
  const exact = voices.filter(v => norm(v.lang) === norm(locale));
  if (exact.length) return { voice: exact.find(v => v.default) || exact.find(v => v.localService) || exact[0], match: 'exact' };
  const same = voices.filter(v => base(v.lang) === base(locale));
  if (same.length) return { voice: same.find(v => v.default) || same.find(v => v.localService) || same[0], match: 'language' };
  if (chosen) return { voice: chosen, match: 'user' };
  return { voice: null, match: null };
}
